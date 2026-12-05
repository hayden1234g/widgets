// Offline check of the relay: node relay/test.mjs  (no Cloudflare account needed)
// Runs the Worker against an in-memory store with throwaway keys whose hashes are swapped in.
import { readFileSync, writeFileSync, mkdtempSync, copyFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";

const here = dirname(fileURLToPath(import.meta.url));
const sha = s => createHash("sha256").update(s).digest("hex");
const dir = mkdtempSync(join(tmpdir(), "relay-"));
let src = readFileSync(join(here, "worker.js"), "utf8");
src = src.replace(/const PUSH_HASH = "\w+"/, `const PUSH_HASH = "${sha("push-test")}"`)
         .replace(/const READ_HASH = "\w+"/, `const READ_HASH = "${sha("read-test")}"`);
writeFileSync(join(dir, "worker.js"), src);
copyFileSync(join(here, "pages.js"), join(dir, "pages.js"));
const { default: worker, Store } = await import(join(dir, "worker.js"));

const mem = new Map();
const store = new Store({ storage: { put: async (k, v) => mem.set(k, v), get: async k => mem.get(k) } });
const env = { STORE: { idFromName: () => "main", get: () => ({ fetch: (u, init) => store.fetch(new Request(u, init)) }) } };
const call = (path, init) => worker.fetch(new Request("https://relay.test" + path, init), env);
const push = (feed, body) => call(`/push/${feed}`, { method: "POST", headers: { "x-push-key": "push-test" }, body: JSON.stringify(body) });

assert.equal((await call("/hoops?key=nope")).status, 403);
assert.equal((await call("/hoops?key=read-test")).status, 404);
assert.equal((await call("/push/hoops", { method: "POST", headers: { "x-push-key": "x" }, body: "{}" })).status, 403);

const hoops = { available: true, win: 63, expected: 5.4, likely: 5, swing: 2, opp: "Dunk <Squad>", days_left: 3,
  open: "https://homeassistant.taile46841.ts.net:10000/v/tok",
  cats: [{ key: "pts", name: "PTS", pct: 79, state: "good", leading: "yes" },
         { key: "reb", name: "REB", pct: 18, state: "bad", leading: "no" }] };
assert.equal((await push("hoops", hoops)).status, 200);
const j = await (await call("/hoops?key=read-test")).json();
assert.equal(j.win, 63);
assert.equal(j.open, "https://relay.test/hoops?key=read-test&view=page", "tap goes to the relay page");
assert.equal(j.app, hoops.open, "the feed's own link is kept as the full-app link");
assert.equal(j.stale, false);

const page = await call("/hoops?key=read-test&view=page");
assert.equal(page.status, 200);
assert.match(page.headers.get("content-type"), /text\/html/);
const html = await page.text();
assert.match(html, /63%/);
assert.match(html, /DUNK &lt;SQUAD&gt;/, "team names are escaped");
assert.ok(!html.includes("<Squad>"));
assert.match(html, /class="row bad"/);
assert.ok(html.includes(hoops.open));
assert.equal((await call("/hoops?key=nope&view=page")).status, 403, "page needs the key too");

await push("hoops", { available: false, note: "No matchup this week" });
assert.match(await (await call("/hoops?key=read-test&view=page")).text(), /No matchup this week/);

const pd = { date: "2026-12-05", total: 134, tier: "productive", label: "Productive", line: "66 to Great",
  must: "Meds left", streak: 3, mult: "1.10", fill: 53.6, decent: 32, productive: 48, great: 80 };
await push("pd", pd);
const pj = await (await call("/pd?key=read-test")).json();
assert.equal(pj.open, "https://relay.test/pd?key=read-test&view=page");
assert.equal(pj.app, "http://100.92.137.51:4816");
const ph = await (await call("/pd?key=read-test&view=page")).text();
assert.match(ph, />134</);
assert.match(ph, /Meds left/);
assert.match(ph, /width:53.6%/);
assert.match(ph, /\/\/100\.92\.137\.51:4816/);

writeFileSync(join(dir, "hoops.html"), html);
writeFileSync(join(dir, "pd.html"), ph);
console.log("relay ok; sample pages in", dir);
