// widget-relay: holds the latest small snapshot from each home app so KWGT widgets can read them
// from any network. The Pi pushes out every few minutes (nothing on the Pi is reachable from the
// internet); phones read here.
//
//   POST /push/<feed>   header X-Push-Key: <push key>   body: the feed's JSON
//   GET  /<feed>?key=<read key>                         -> the JSON + "relay_at", "relay_age_min", "stale"
//   POST /push-img/<image>   same push key, body: a JPEG or PNG (the printer's finished-print picture)
//   GET  /img/<image>?key=<read key>                    -> the picture (extra ?v= is ignored; it busts KWGT's cache)
//
// The keys are never in this public code: only their SHA-256 hashes are. The real keys live on the
// Pi (push) and inside the widget files on the phone (read). Storage is one Durable Object, created
// automatically on deploy, so there's nothing to set up in the dashboard.

const PUSH_HASH = "16c1b7af0db3ce434ca5f84eac9987fe83287a6f74a6b1218761e766690f2f1f";
const READ_HASH = "cdcf95d6d785f3d54bcc19e1ff06f81f4c7cbeb5a7807e4ddd85c75ae5e4ecbf";
const FEEDS = new Set(["hoops", "pd", "bambu"]);
const IMAGES = new Set(["bambu"]);
const MAX_IMG = 1000000;    // print pictures are ~20-300 KB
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
    if (feed.startsWith("rn/")) {   // Roundnet sync: the raw JSON, saved only if it exists or x-create says so
      if (req.method === "PUT") {
        if (req.headers.get("x-create") !== "1" && (await this.ctx.storage.get(feed)) === undefined)
          return new Response("none", { status: 404 });
        await this.ctx.storage.put(feed, await req.text());
        return new Response("ok");
      }
      const v = await this.ctx.storage.get(feed);
      return v === undefined ? new Response("none", { status: 404 }) : new Response(v);
    }
    const isImg = feed.startsWith("img/");
    if (req.method === "PUT") {
      const v = isImg ? { at: Date.now(), type: req.headers.get("content-type"), bytes: await req.arrayBuffer() }
                      : { at: Date.now(), body: await req.text() };
      await this.ctx.storage.put(feed, v);
      return new Response("ok");
    }
    const v = await this.ctx.storage.get(feed);
    if (!v) return new Response("none", { status: 404 });
    if (isImg) return new Response(v.bytes, { headers: { "content-type": v.type, "cache-control": "no-store" } });
    return json(v);
  }
}

// ---- Roundnet Ranking Report sync (Nathan's page, https://roundweb.github.io/roundnet-rankings/) ----
// The same calls jsonblob.com took, which the page used before:
//   POST /roundnet/blob        body: the page's sync JSON  -> 201, Location: /roundnet/blob/<id>
//   GET  /roundnet/blob/<id>                                -> that JSON, or 404
//   PUT  /roundnet/blob/<id>   body: the page's sync JSON  -> 200; 404 if it doesn't exist, except "jb..." ids
//                                                             (an old jsonblob link carried over), which it creates
// The id is the secret (32 random hex characters). Links are stored in the relay's Durable Object under
// "rn/<id>" keys (no new Durable Object class, so no migration); the routes below only ever touch rn/ keys,
// and the relay routes only touch their own feed names.
const RN_ORIGINS = new Set(["https://roundweb.github.io", "http://localhost:4895", "http://127.0.0.1:4895"]);
const RN_MAX = 1000000;   // the page trims its history to stay under 900 KB
const RN_ID = /^([0-9a-f]{32}|jb[\w-]{6,78})$/;

async function roundnet(req, env, parts) {
  const origin = req.headers.get("origin") || "";
  const cors = {
    "access-control-allow-origin": RN_ORIGINS.has(origin) ? origin : "https://roundweb.github.io",
    "access-control-allow-methods": "GET, POST, PUT, OPTIONS",
    "access-control-allow-headers": "content-type, accept",
    "access-control-expose-headers": "Location, X-jsonblob-id",
    "access-control-max-age": "86400", "vary": "Origin",
  };
  const out = (body, status = 200, extra = {}) => new Response(typeof body === "string" ? body : JSON.stringify(body), {
    status, headers: { ...cors, "content-type": "application/json", "cache-control": "no-store", ...extra } });
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  if (parts[1] !== "blob" || parts.length > 3) return out({ error: "not found" }, 404);
  const id = parts[2];
  const store = env.STORE.get(env.STORE.idFromName("main"));
  if (id && !RN_ID.test(id)) return out({ error: "not found" }, 404);

  if (req.method === "GET" && id) {
    const r = await store.fetch(`https://store/rn/${id}`);
    return r.status === 200 ? out(await r.text()) : out({ error: "not found" }, 404);
  }
  if ((req.method === "POST" && !id) || (req.method === "PUT" && id)) {
    if (!RN_ORIGINS.has(origin)) return out({ error: "only from the Roundnet page" }, 403);
    const body = await req.text();
    if (new TextEncoder().encode(body).length > RN_MAX) return out({ error: "too big" }, 413);
    let o;
    try { o = JSON.parse(body); } catch { return out({ error: "not json" }, 400); }
    if (!o || o.app !== "roundnets-rankings") return out({ error: "not a Roundnet sync" }, 400);
    if (req.method === "POST") {
      const nid = [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, "0")).join("");
      await store.fetch(`https://store/rn/${nid}`, { method: "PUT", body, headers: { "x-create": "1" } });
      return out({ id: nid }, 201, { Location: `/roundnet/blob/${nid}`, "X-jsonblob-id": nid });
    }
    const r = await store.fetch(`https://store/rn/${id}`, { method: "PUT", body, headers: { "x-create": id.startsWith("jb") ? "1" : "0" } });
    return r.status === 200 ? out({ ok: true }) : out({ error: "not found" }, 404);
  }
  return out({ error: "not found" }, 404);
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const parts = url.pathname.split("/").filter(Boolean);
    if (parts[0] === "roundnet") return roundnet(req, env, parts);
    const store = env.STORE.get(env.STORE.idFromName("main"));

    if (req.method === "POST" && parts[0] === "push" && FEEDS.has(parts[1])) {
      if (await sha256(req.headers.get("x-push-key") || "") !== PUSH_HASH) return json({ error: "bad key" }, 403);
      const body = await req.text();
      if (body.length > MAX_BYTES) return json({ error: "too big" }, 413);
      try { JSON.parse(body); } catch { return json({ error: "not json" }, 400); }
      await store.fetch(`https://store/${parts[1]}`, { method: "PUT", body });
      return json({ ok: true });
    }

    if (req.method === "POST" && parts[0] === "push-img" && IMAGES.has(parts[1])) {
      if (await sha256(req.headers.get("x-push-key") || "") !== PUSH_HASH) return json({ error: "bad key" }, 403);
      const type = (req.headers.get("content-type") || "").split(";")[0].trim();
      if (type !== "image/jpeg" && type !== "image/png") return json({ error: "jpeg or png only" }, 415);
      const bytes = await req.arrayBuffer();
      if (bytes.byteLength > MAX_IMG) return json({ error: "too big" }, 413);
      await store.fetch(`https://store/img/${parts[1]}`, { method: "PUT", body: bytes, headers: { "content-type": type } });
      return json({ ok: true });
    }

    // GET /img/<image>?key=<read key>, or /img/<image>/<read key>/<anything>.png: the key in the path, for
    // image loaders (KWGT) that drop or mangle a query string
    if (req.method === "GET" && parts[0] === "img" && (parts.length === 2 || parts.length === 4) && IMAGES.has(parts[1])) {
      const key = parts.length === 4 ? decodeURIComponent(parts[2]) : (url.searchParams.get("key") || "");
      if (await sha256(key) !== READ_HASH) return json({ error: "bad key" }, 403);
      const r = await store.fetch(`https://store/img/${parts[1]}`);
      return r.status === 200 ? r : json({ error: "nothing pushed yet" }, 404);
    }

    if (req.method === "GET" && parts.length === 1 && FEEDS.has(parts[0])) {
      if (await sha256(url.searchParams.get("key") || "") !== READ_HASH) return json({ error: "bad key" }, 403);
      const r = await store.fetch(`https://store/${parts[0]}`);
      if (r.status !== 200) return json({ error: "nothing pushed yet" }, 404);
      const { at, body } = await r.json();
      const age = Math.round((Date.now() - at) / 60000);
      return json({ ...JSON.parse(body), relay_at: new Date(at).toISOString(), relay_age_min: age,
                    stale: age > STALE_MIN });
    }

    return json({ error: "not found" }, 404);
  },
};
