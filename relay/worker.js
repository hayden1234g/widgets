// widget-relay: holds the latest small snapshot from each home app so KWGT widgets can read them
// from any network. The Pi pushes out every few minutes (nothing on the Pi is reachable from the
// internet); phones read here.
//
//   POST /push/<feed>   header X-Push-Key: <push key>   body: the feed's JSON
//   GET  /<feed>?key=<read key>                         -> the JSON + "relay_at", "relay_age_min", "stale",
//                                                          "open" (the page below) and "app" (the full app)
//   GET  /<feed>?key=<read key>&view=page               -> a small read-only page of the same snapshot
//
// Widget taps open the page, so they work on any network. The page links on to the full app, which
// still needs Tailscale. The page's look lives in relay/pages.js and goes live on push to main.
//
// The keys are never in this public code: only their SHA-256 hashes are. The real keys live on the
// Pi (push) and inside the widget files on the phone (read). Storage is one Durable Object, created
// automatically on deploy, so there's nothing to set up in the dashboard.

const PUSH_HASH = "16c1b7af0db3ce434ca5f84eac9987fe83287a6f74a6b1218761e766690f2f1f";
const READ_HASH = "cdcf95d6d785f3d54bcc19e1ff06f81f4c7cbeb5a7807e4ddd85c75ae5e4ecbf";
import { PAGES } from "./pages.js";

const FEEDS = new Set(["hoops", "pd"]);
// Where "Open the full app" goes (Tailscale). Hoops' own link from the feed wins when it has one.
const APP_LINKS = { hoops: "https://homeassistant.taile46841.ts.net", pd: "http://100.92.137.51:4816" };
const STALE_MIN = 30;       // older than this and the widget can say so
const MAX_BYTES = 20000;    // snapshots are tiny; refuse anything big

async function sha256(s) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, "0")).join("");
}

const json = (obj, status = 200) => new Response(JSON.stringify(obj), {
  status, headers: { "content-type": "application/json", "cache-control": "no-store" },
});

export class Store {
  constructor(ctx) { this.ctx = ctx; }
  async fetch(req) {
    const feed = new URL(req.url).pathname.slice(1);
    if (req.method === "PUT") {
      await this.ctx.storage.put(feed, { at: Date.now(), body: await req.text() });
      return new Response("ok");
    }
    const v = await this.ctx.storage.get(feed);
    return v ? json(v) : new Response("none", { status: 404 });
  }
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const parts = url.pathname.split("/").filter(Boolean);
    const store = env.STORE.get(env.STORE.idFromName("main"));

    if (req.method === "POST" && parts[0] === "push" && FEEDS.has(parts[1])) {
      if (await sha256(req.headers.get("x-push-key") || "") !== PUSH_HASH) return json({ error: "bad key" }, 403);
      const body = await req.text();
      if (body.length > MAX_BYTES) return json({ error: "too big" }, 413);
      try { JSON.parse(body); } catch { return json({ error: "not json" }, 400); }
      await store.fetch(`https://store/${parts[1]}`, { method: "PUT", body });
      return json({ ok: true });
    }

    if (req.method === "GET" && parts.length === 1 && FEEDS.has(parts[0])) {
      if (await sha256(url.searchParams.get("key") || "") !== READ_HASH) return json({ error: "bad key" }, 403);
      const r = await store.fetch(`https://store/${parts[0]}`);
      if (r.status !== 200) return json({ error: "nothing pushed yet" }, 404);
      const { at, body } = await r.json();
      const age = Math.round((Date.now() - at) / 60000);
      const data = JSON.parse(body);
      const page = `${url.origin}/${parts[0]}?key=${encodeURIComponent(url.searchParams.get("key"))}&view=page`;
      const snap = { ...data, relay_at: new Date(at).toISOString(), relay_age_min: age, stale: age > STALE_MIN,
                     open: page, app: data.open || APP_LINKS[parts[0]] };
      if (url.searchParams.get("view") === "page") {
        return new Response(PAGES[parts[0]](snap), {
          headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store",
                     "referrer-policy": "no-referrer", "x-robots-tag": "noindex" },
        });
      }
      return json(snap);
    }

    return json({ error: "not found" }, 404);
  },
};
