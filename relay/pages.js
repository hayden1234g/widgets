// Read-only pages the widgets open on tap. Each renders one relay snapshot (see worker.js), so they work
// on any network and never reach the Pi. Edit and push to restyle: the Worker redeploys on push to main.
// Colors match the widgets' style files.

const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const num = (v, d = 0) => (Number.isFinite(Number(v)) ? Number(v) : d);
const safeUrl = u => (/^https?:\/\//i.test(String(u || "")) ? String(u) : "");

const CSS = `
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:#12151f;color:#f3f5fb;font:16px/1.35 system-ui,-apple-system,Roboto,sans-serif}
main{max-width:480px;margin:0 auto;padding:20px 16px 32px}
.card{background:#1b2033;border-radius:18px;padding:18px 16px;margin-bottom:12px}
h1{font-size:15px;font-weight:600;color:#9aa3b8;margin:0 0 6px;letter-spacing:.02em}
.big{font-size:56px;font-weight:700;line-height:1}
.sub{color:#9aa3b8;font-size:14px;margin-top:6px}
.row{display:flex;align-items:center;gap:10px;padding:9px 12px;border-radius:10px;margin-top:6px}
.row .n{flex:1;min-width:0;font-weight:600}.row .t{font-size:12px;color:#d4d9e8;white-space:nowrap}
.row .p{width:44px;text-align:right;font-weight:700}
.good{background:rgba(50,138,92,.7)}.swing{background:rgba(162,122,34,.7)}.bad{background:rgba(163,59,59,.7)}
.bar{position:relative;height:12px;background:#2c3246;border-radius:6px;margin:14px 0 4px}
.bar i{position:absolute;left:0;top:0;bottom:0;border-radius:6px}
.bar b{position:absolute;top:-5px;width:3px;height:22px;background:#aeb6cc;border-radius:1px}
.ticks{position:relative;height:16px;font-size:11px;color:#9aa3b8}
.ticks span{position:absolute;transform:translateX(-50%);white-space:nowrap}
.must{color:#f08a8a;font-weight:600;margin-top:8px}
.foot{color:#9aa3b8;font-size:13px;text-align:center;margin-top:14px}
a.btn{display:block;text-align:center;padding:12px;border-radius:12px;background:#2c3246;color:#f3f5fb;text-decoration:none;font-weight:600}
.stale{color:#f0a13f}
`;

function shell(title, body, snap) {
  const app = safeUrl(snap.app);
  const age = num(snap.relay_age_min);
  const asOf = `Updated ${age < 1 ? "just now" : age + " min ago"}`;
  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<meta http-equiv="refresh" content="300"><title>${esc(title)}</title><style>${CSS}</style></head>
<body><main>${body}
${app ? `<a class="btn" href="${esc(app)}">Open the full app (needs Tailscale)</a>` : ""}
<div class="foot${snap.stale ? " stale" : ""}">${asOf}${snap.stale ? " · the Pi hasn't sent anything lately" : ""}</div>
</main></body></html>`;
}

const LEAD = { yes: "leading", no: "trailing", tied: "tied" };

function hoops(s) {
  if (!s.available) {
    return shell("Hoops", `<div class="card"><h1>HOOPS</h1><div class="sub">${esc(s.note || "No matchup this week")}</div></div>`, s);
  }
  const win = num(s.win);
  const days = num(s.days_left);
  const cats = (Array.isArray(s.cats) ? s.cats : []).map(c => {
    const st = ["good", "swing", "bad"].includes(c.state) ? c.state : "swing";
    return `<div class="row ${st}"><span class="n">${esc(c.name)}</span>` +
      `<span class="t">${esc(LEAD[c.leading] || "")}</span><span class="p">${num(c.pct)}%</span></div>`;
  }).join("");
  return shell("Hoops", `
<div class="card"><h1>THIS WEEK${s.opp ? " VS " + esc(String(s.opp).toUpperCase()) : ""}</h1>
<div class="big" style="color:${win >= 50 ? "#6fd39b" : "#f08a8a"}">${win}%</div>
<div class="sub">chance to win · ${num(s.likely)} likely, ${num(s.swing)} swing · about ${esc(num(s.expected))} cats expected</div>
<div class="sub">${days} day${days === 1 ? "" : "s"} left</div></div>
<div class="card"><h1>CATEGORIES</h1>${cats}</div>`, s);
}

const TIER = { low: "#8a93a8", decent: "#4f8fb3", productive: "#f0a13f", great: "#e7cf5a", rest: "#9b86d6" };

function pd(s) {
  const col = TIER[s.tier] || TIER.low;
  const pct = v => Math.max(0, Math.min(100, num(v)));
  const ticks = [["decent", "Decent"], ["productive", "Productive"], ["great", "Great"]]
    .filter(([k]) => s[k] !== undefined);
  return shell("Productive Day", `
<div class="card"><h1>TODAY${s.date ? " · " + esc(s.date) : ""}</h1>
<div class="big" style="color:${col}">${num(s.total)}</div>
<div class="sub" style="color:${col};font-weight:600;font-size:16px">${esc(s.label)}</div>
<div class="sub">${esc(s.line)}</div>
${s.must ? `<div class="must">${esc(s.must)}</div>` : ""}
<div class="bar"><i style="width:${pct(s.fill)}%;background:${col}"></i>${ticks.map(([k]) => `<b style="left:${pct(s[k])}%"></b>`).join("")}</div>
<div class="ticks">${ticks.map(([k, n]) => `<span style="left:${pct(s[k])}%${k === "decent" ? ";transform:translateX(calc(-100% + 2px))" : ""}">${n}</span>`).join("")}</div>
${num(s.streak) ? `<div class="sub">Streak ${num(s.streak)} · ×${esc(s.mult)}</div>` : ""}</div>`, s);
}

export const PAGES = { hoops, pd };
