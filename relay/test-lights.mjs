// Offline check of the lights path: node relay/test-lights.mjs  (no Cloudflare or Home Assistant needed)
// Serves the Worker (in-memory store, throwaway keys) and a fake Home Assistant on localhost, queues taps the
// way the widget's flow does, runs push.sh once, and checks Home Assistant got the right calls and the feed went up.
import { readFileSync, writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import assert from "node:assert/strict";
const run = promisify(execFile);

const here = dirname(fileURLToPath(import.meta.url));
const sha = s => createHash("sha256").update(s).digest("hex");
const dir = mkdtempSync(join(tmpdir(), "relay-"));
let src = readFileSync(join(here, "worker.js"), "utf8");
src = src.replace(/const PUSH_HASH = "\w+"/, `const PUSH_HASH = "${sha("push-test")}"`)
         .replace(/const READ_HASH = "\w+"/, `const READ_HASH = "${sha("read-test")}"`)
         .replace(/const CONTROL_HASH = "\w+"/, `const CONTROL_HASH = "${sha("control-test")}"`);
writeFileSync(join(dir, "worker.js"), src);
const { default: worker, Store } = await import(join(dir, "worker.js"));

const mem = new Map();
const store = new Store({ storage: { put: async (k, v) => mem.set(k, v), get: async k => mem.get(k),
                                     delete: async k => mem.delete(k) } });
const env = { STORE: { idFromName: () => "main", get: () => ({ fetch: (u, init) => store.fetch(new Request(u, init)) }) } };
const call = (path, init) => worker.fetch(new Request("https://relay.test" + path, init), env);
const tap = (cmd, key = "control-test") => call(`/cmd/lights?key=${key}&do=${encodeURIComponent(cmd)}`, { method: "POST" });

const body = req => new Promise(r => { const c = []; req.on("data", d => c.push(d)); req.on("end", () => r(Buffer.concat(c))); });
const relay = createServer(async (req, res) => {
  const b = await body(req);
  const r = await worker.fetch(new Request("http://relay.test" + req.url,
    { method: req.method, headers: req.headers, body: req.method === "POST" ? b : undefined }), env);
  res.writeHead(r.status, Object.fromEntries(r.headers)); res.end(Buffer.from(await r.arrayBuffer()));
});
const feed = { n: 1, all: ",light.a,light.b,", upd: "4:12 PM",
  r0: { name: "Den", on: 1, t: 2, ids: "light.a,light.b",
        l0: { id: "light.a", n: "Lamp", on: 1, c: "#FFFFA757", ct: "#4DFFA757", b: 20 },
        l1: { id: "light.b", n: "Ceiling", on: 0, c: "", ct: "", b: -1 } } };
const calls = [];
const ha = createServer(async (req, res) => {
  const b = await body(req);
  if (req.headers.authorization !== "Bearer ha-test") { res.writeHead(401); return res.end(); }
  if (req.url === "/api/template") {
    const t = JSON.parse(b.toString()).template;   // push.sh must send valid JSON
    if (!t.includes("set rooms")) { res.writeHead(400); return res.end(); }
    res.writeHead(200, { "content-type": "text/plain" }); return res.end(JSON.stringify(feed));
  }
  if (req.url.startsWith("/api/services/")) {
    calls.push([req.url, JSON.parse(b.toString())]);
    res.writeHead(200, { "content-type": "application/json" }); return res.end("[]");
  }
  res.writeHead(404); res.end();
});
await new Promise(r => relay.listen(0, r)); await new Promise(r => ha.listen(0, r));
const runPush = () => run("sh", [join(here, "push.sh")], { env: { ...process.env, ONCE: "1",
  RELAY_URL: `http://127.0.0.1:${relay.address().port}`, PUSH_KEY: "push-test", HA_TOKEN: "ha-test",
  HA_URL: `http://127.0.0.1:${ha.address().port}`, HOOPS_KEY: "x", BAMBU_TEMPLATE: "/nonexistent",
  LIGHTS_TEMPLATE_URL: "file://" + join(here, "lights.jinja"), LIGHTS_TEMPLATE: join(dir, "lights.jinja") } });

try {
  // the relay only takes well-formed commands with the control key
  assert.equal((await tap("t:light.a", "read-test")).status, 403);
  assert.equal((await tap("t:light.a; rm -rf /")).status, 400);
  assert.equal((await tap("x:light.a")).status, 400);
  assert.equal((await call("/cmd/lights", { headers: { "x-push-key": "nope" } })).status, 403);
  // the widget's flow: ?do= in the address, and the form body as well
  assert.equal((await tap("t:light.a")).status, 200);
  assert.equal((await call("/cmd/lights?key=control-test", { method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" }, body: "do=o:light.a,light.b,light.zzz" })).status, 200);
  assert.equal((await tap("t:light.not_listed")).status, 200);

  await runPush();
  assert.deepEqual(calls, [
    ["/api/services/homeassistant/toggle", { entity_id: "light.a" }],
    ["/api/services/homeassistant/turn_off", { entity_id: ["light.a", "light.b"] }],   // light.zzz isn't on the list
  ]);
  // the queue is empty now, and the fresh states are up for the widget
  assert.equal(await (await call("/cmd/lights", { headers: { "x-push-key": "push-test" } })).text(), "");
  const j = await (await call("/lights?key=read-test")).json();
  assert.equal(j.r0.l0.n, "Lamp"); assert.equal(j.stale, false);

  // a tap the Pi didn't pick up within a minute is dropped
  await tap("t:light.b");
  mem.get("q/lights")[0].at -= 61000;
  calls.length = 0;
  await runPush();
  assert.deepEqual(calls, []);
  console.log("lights relay + push.sh: ok");
} finally { relay.close(); ha.close(); }
