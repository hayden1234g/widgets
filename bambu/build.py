"""Bambu printer widget (2 wide x 2 tall, no picture): the job name, a big % with the state beside it in the
state color, "1h 23m left · 3:23 PM" (or "Done 2:14 PM", "Printer offline"), the printer's error or the layer,
and a progress bar along the bottom. Tap refreshes, then opens Bambu Handy.

Data: the widget relay (relay/worker.js on Cloudflare). The Pi asks Home Assistant's Bambu Lab
integration for the printer every 5 min (relay/push.sh renders relay/bambu.jinja) and pushes the feed,
so it works on any network. The relay's read key is baked into the .kwgt, so the .kwgt stays out of git.
Colors, texts and tap target are live from bambu/bambu.style.json on GitHub; the sizes under "layout"
are baked in when the .kwgt is built.
Run:  python bambu/build.py  -> bambu/bambu.kwgt
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from kustom import Style, bind, text, visible, rect, write_kwgt, check, jpeg  # noqa: E402

RELAY = "https://widgets.hayden1234g.workers.dev/"
READ_KEY = (HERE.parent / "relay" / "read.key").read_text().strip()
st = Style(HERE / "bambu.style.json", "bambu/bambu.style.json")
L = lambda k: str(st.get("layout." + k))     # sizes are baked in (not read live): fewer moving parts
F = lambda path: f'wg(gv(bx), json, ".{path}")'
Wd, Ht = "si(rwidth)", "si(rheight)"
UNIT = f"if({Wd} < {Ht}, {Wd}, {Ht})"          # text scales with the widget's shorter side
U = lambda e: f"$({UNIT})*({e})$"
MX = L("margin_x")
TW = f"{Wd}*(1 - 2*{MX})"                     # full width between the side margins
NODATA = f'{F("state")}=""'
S = F("state")
SHOWS_PCT = f'{F("active")}="true" | {S}="finish" | {S}="failed"'
STATE_COLOR = (f'$if({S}="running" | {S}="prepare" | {S}="slicing" | {S}="init", {st("colors.printing")}, '
               f'{S}="pause", {st("colors.paused")}, {S}="finish", {st("colors.done")}, '
               f'{S}="failed", {st("colors.failed")}, {st("colors.idle")})$')

task = text(f'$if({NODATA}, {st("text.offline")}, {F("task")}="", {st("text.no_job")}, {F("task")})$',
            U(L("task")), st.color("task"), "Job name", f"${TW}$")
status = bind({"internal_type": "StackLayerModule", "internal_title": "Percent and state",
               "config_stacking": "HORIZONTAL_BOTTOM", "viewgroup_items": [
                   visible(f'({SHOWS_PCT})=0', bind(text(f'${F("pct")} + "%"$', U(L("pct")), STATE_COLOR, "Percent"),
                                                  position_padding_right=U(L("gap"))), "Percent shown"),
                   text(f'${F("label")}$', U(L("label")), STATE_COLOR, "State"),
               ]})
line = text(f'$if({F("stale")}="true", "As of " + {F("relay_age_min")} + "m ago", {F("line")})$',
            U(L("line")), st.color("line"), "Time left", f"${TW}$")
error = text(f'${F("error")}$', U(L("extra")), st.color("error"), "Error", f"${TW}$")
layer = text(f'${F("layer")}$', U(L("extra")), st.color("dim"), "Layer", f"${TW}$")
# The text block sits centred in the space above the bar.
info = bind({"internal_type": "StackLayerModule", "internal_title": "Job", "config_stacking": "VERTICAL_LEFT",
             "position_anchor": "CENTERLEFT", "viewgroup_items": [
                 task,
                 visible(NODATA, status, "State line"),
                 visible(f'{NODATA} | {F("line")}=""', line, "Time line"),
                 visible(f'{F("error")}=""', error, "Error line"),
                 visible(f'{st.off("layer")} | {F("error")}!="" | {F("layer")}=""', layer, "Layer line"),
             ]}, position_offset_x=f"${Wd}*{MX}$", position_offset_y=f'$-{Ht}*{L("lift")}$')
bar = visible(f'{st.off("bar")} | ({SHOWS_PCT})=0', {
    "internal_type": "OverlapLayerModule", "internal_title": "Bar", "position_anchor": "BOTTOMLEFT",
    "viewgroup_items": [
        rect("Track", f"${TW}$", U(L("bar")), U(f'{L("bar")}/2'), st.color("track"), position_anchor="CENTERLEFT"),
        rect("Fill", f'$({TW})*{F("pct")}/100$', U(L("bar")), U(f'{L("bar")}/2'), STATE_COLOR,
             position_anchor="CENTERLEFT"),
    ]}, "Bar shown", position_anchor="BOTTOMLEFT")
bar = bind(bar, position_offset_x=f"${Wd}*{MX}$", position_offset_y=f'${Ht}*{L("margin_bottom")}$')
card = rect("Card", f"${Wd}$", f"${Ht}$", f'$({UNIT})*{L("corner")}$', st.color("card"), position_anchor="CENTER")


def thumbnail(w=1024, h=1024, aspect=1.1):
    from PIL import Image, ImageDraw, ImageFont
    c, s = st.get("colors"), st.get("layout")
    rgb = lambda v: "#" + v[3:]

    def font(px):
        for name in ("arial.ttf", "DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(name, int(px))
            except OSError:
                pass
        return ImageFont.load_default()

    img = Image.new("RGB", (w, h), "#2f3542")
    d = ImageDraw.Draw(img)
    ch = h * 0.94
    cw = ch / aspect
    x0, y0 = (w - cw) / 2, (h - ch) / 2
    u = min(cw, ch)
    d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=u * s["corner"], fill=rgb(c["card"]))
    col = rgb(c["printing"])
    rows = [("A1 benchy", s["task"]), ("42%", s["pct"]), ("1h 23m left · 3:23 PM", s["line"]), ("Layer 120 of 300", s["extra"])]
    total = sum(u * k * 1.2 for _, k in rows)
    x = x0 + cw * s["margin_x"]
    y = y0 + ch / 2 - ch * s["lift"] - total / 2
    d.text((x, y), rows[0][0], fill=rgb(c["task"]), font=font(u * s["task"])); y += u * s["task"] * 1.2
    d.text((x, y), "42%", fill=col, font=font(u * s["pct"]))
    lx = x + d.textlength("42%", font=font(u * s["pct"])) + u * s["gap"]
    d.text((lx, y + u * (s["pct"] - s["label"]) * 0.85), "Printing", fill=col, font=font(u * s["label"]))
    y += u * s["pct"] * 1.2
    d.text((x, y), rows[2][0], fill=rgb(c["line"]), font=font(u * s["line"])); y += u * s["line"] * 1.2
    d.text((x, y), rows[3][0], fill=rgb(c["dim"]), font=font(u * s["extra"]))
    bw, bh = cw * (1 - 2 * s["margin_x"]), u * s["bar"]
    by = y0 + ch - ch * s["margin_bottom"] - bh
    d.rounded_rectangle([x, by, x + bw, by + bh], radius=bh / 2, fill=rgb(c["track"]))
    d.rounded_rectangle([x, by, x + bw * 0.42, by + bh], radius=bh / 2, fill=col)
    return img


if __name__ == "__main__":
    preset = write_kwgt(
        HERE / "bambu.kwgt", "Bambu printer", "Print job, progress, time left and errors; tap opens Bambu Handy",
        {"bx": {"index": 0, "type": "TEXT", "title": "Relay feed (private key, don't share)", "value": RELAY + "bambu?key=" + READ_KEY},
         "st": {"index": 1, "type": "TEXT", "title": "Style URL (edit the file on GitHub)", "value": st.url}},
        [card, info, bar],
        # tap: refresh the numbers from the relay (works on any network), then open Bambu Handy
        [{"type": "SINGLE_TAP", "action": "KUSTOM_ACTION", "kustom_action": "TEXT_UPDATE"},
         {"type": "SINGLE_TAP", "action": "OPEN_LINK", "url": f'${st("tap_url")}$'}],
        jpeg(thumbnail()), features="DOWNLOAD")
    print("formulas checked:", check(preset))
    thumbnail().save(HERE / "preview.png")
    print("wrote", HERE / "bambu.kwgt")
