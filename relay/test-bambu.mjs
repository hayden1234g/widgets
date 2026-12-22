// Offline check of the Bambu path: node relay/test-bambu.mjs  (no Cloudflare or Home Assistant needed)
// Serves the Worker (in-memory store, throwaway keys) and a fake Home Assistant on localhost, runs
// push.sh once against them, then reads the feed and the picture back the way the widget does.
import { readFileSync, writeFileSync, mkdtempSync, copyFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
const run = promisify(execFile);   // async: the servers below live in this process
import assert from "node:assert/strict";

const here = dirname(fileURLToPath(import.meta.url));
const sha = s => createHash("sha256").update(s).digest("hex");
const dir = mkdtempSync(join(tmpdir(), "relay-"));
let src = readFileSync(join(here, "worker.js"), "utf8");
src = src.replace(/const PUSH_HASH = "\w+"/, `const PUSH_HASH = "${sha("push-test")}"`)
         .replace(/const READ_HASH = "\w+"/, `const READ_HASH = "${sha("read-test")}"`);
writeFileSync(join(dir, "worker.js"), src);
if (existsSync(join(here, "pages.js"))) copyFileSync(join(here, "pages.js"), join(dir, "pages.js"));
const { default: worker, Store } = await import(join(dir, "worker.js"));

const mem = new Map();
const store = new Store({ storage: { put: async (k, v) => mem.set(k, v), get: async k => mem.get(k) } });
const env = { STORE: { idFromName: () => "main", get: () => ({ fetch: (u, init) => store.fetch(new Request(u, init)) }) } };
const call = (path, init) => worker.fetch(new Request("https://relay.test" + path, init), env);

// Worker served over HTTP for push.sh
const body = req => new Promise(r => { const c = []; req.on("data", d => c.push(d)); req.on("end", () => r(Buffer.concat(c))); });
const relay = createServer(async (req, res) => {
  const b = await body(req);
  const r = await worker.fetch(new Request("http://relay.test" + req.url,
    { method: req.method, headers: req.headers, body: req.method === "POST" ? b : undefined }), env);
  res.writeHead(r.status, Object.fromEntries(r.headers)); res.end(Buffer.from(await r.arrayBuffer()));
});
const PNG = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47]), Buffer.alloc(2000, 7)]);
const feed = { state: "running", label: "Printing", active: true, task: "Benchy", pct: 42, left: "1h 23m",
  eta: "3:23 PM", stage: "Printing", layer: "Layer 120 of 300", line: "1h 23m left · 3:23 PM", error: "",
  ended: "", pic: "image.a1_cover_image", pic_v: "1797444000" };
const seen = [];
const ha = createServer(async (req, res) => {
  const b = await body(req);
  seen.push(req.url);
  if (req.headers.authorization !== "Bearer ha-test") { res.writeHead(401); return res.end(); }
  if (req.url === "/api/template") {
    const t = JSON.parse(b.toString()).template;   // push.sh must send valid JSON
    assert.ok(t.includes("integration_entities('bambu_lab')"), "the template arrives whole");
    res.writeHead(200, { "content-type": "text/plain" }); return res.end(JSON.stringify(feed));
  }
  if (req.url === "/api/image_proxy/image.a1_cover_image") { res.writeHead(200, { "content-type": "image/png" }); return res.end(PNG); }
  res.writeHead(404); res.end();
});
await new Promise(r => relay.listen(0, r)); await new Promise(r => ha.listen(0, r));
const runPush = () => run("sh", [join(here, "push.sh")], { env: { ...process.env, ONCE: "1",
  RELAY_URL: `http://127.0.0.1:${relay.address().port}`, PUSH_KEY: "push-test", HA_TOKEN: "ha-test",
  HA_URL: `http://127.0.0.1:${ha.address().port}`, HOOPS_KEY: "x",
  LIGHTS_TEMPLATE_URL: "file:///nonexistent", LIGHTS_TEMPLATE: join(dir, "no-lights.jinja") } });   // lights: see test-lights.mjs

try {
  await runPush();
  const j = await (await call("/bambu?key=read-test")).json();
  assert.equal(j.task, "Benchy"); assert.equal(j.pct, 42); assert.equal(j.line, feed.line); assert.equal(j.stale, false);
  const img = await call("/img/bambu?key=read-test&v=1797444000");
  assert.equal(img.status, 200); assert.equal(img.headers.get("content-type"), "image/png");
  assert.deepEqual(Buffer.from(await img.arrayBuffer()), PNG);
  assert.equal((await call("/img/bambu?key=nope")).status, 403);
  const img2 = await call("/img/bambu/read-test/1797444000.png");
  assert.equal(img2.status, 200); assert.deepEqual(Buffer.from(await img2.arrayBuffer()), PNG);
  assert.equal((await call("/img/bambu/nope/1.png")).status, 403);
  assert.equal((await call("/push-img/bambu", { method: "POST", headers: { "x-push-key": "x", "content-type": "image/png" }, body: PNG })).status, 403);
  assert.equal((await call("/push-img/bambu", { method: "POST", headers: { "x-push-key": "push-test", "content-type": "text/html" }, body: "<b>" })).status, 415);
  assert.equal((await call("/push-img/hoops", { method: "POST", headers: { "x-push-key": "push-test", "content-type": "image/png" }, body: PNG })).status, 404);
  // without a token push.sh leaves Home Assistant alone
  seen.length = 0;
  await run("sh", [join(here, "push.sh")], { env: { ...process.env, ONCE: "1", RELAY_URL: "http://127.0.0.1:1", HA_TOKEN: "" } });
  assert.equal(seen.length, 0);
  console.log("bambu relay + push.sh: ok");
} finally { relay.close(); ha.close(); }
