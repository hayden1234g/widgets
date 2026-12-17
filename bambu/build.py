"""Bambu printer widget (2 wide x 1 tall): the job's picture on the left (plate preview while printing,
the camera still once it ends if the camera works), then the job name, the % and state in the state
color, "1h 23m left · 3:23 PM" (or "Done 2:14 PM", "Printer offline"), the printer's error or the
layer, and a progress bar. Tap refreshes, then opens Bambu Handy.

Data: the widget relay (relay/worker.js on Cloudflare). The Pi asks Home Assistant's Bambu Lab
integration for the printer every 5 min (relay/push.sh renders relay/bambu.jinja) and pushes the feed and
the picture, so it works on any network. The relay's read key is baked into the .kwgt, so the .kwgt
stays out of git. Look and tap target are live from bambu/bambu.style.json on GitHub.
Run:  python bambu/build.py  -> bambu/bambu.kwgt
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from kustom import Style, unit, bind, text, visible, rect, write_kwgt, check, jpeg  # noqa: E402

RELAY = "https://widgets.hayden1234g.workers.dev/"
READ_KEY = (HERE.parent / "relay" / "read.key").read_text().strip()
st = Style(HERE / "bambu.style.json", "bambu/bambu.style.json")
F = lambda path: f'wg(gv(bx), json, ".{path}")'
UNIT = unit(st("size.fit_height"))
U = lambda e: f"${UNIT}*({e})$"
Wd, Ht = "si(rwidth)", "si(rheight)"
MX = st("size.margin_x")
NODATA = f'{F("state")}=""'
S = F("state")
NOPIC = f'{st.off("pic")} | {F("pic")}=""'
STATE_COLOR = (f'$if({S}="running" | {S}="prepare" | {S}="slicing" | {S}="init", {st("colors.printing")}, '
               f'{S}="pause", {st("colors.paused")}, {S}="finish", {st("colors.done")}, '
               f'{S}="failed", {st("colors.failed")}, {st("colors.idle")})$')
# The bar is the filament's color while printing (feed `fil`), else the state color.
BAR_COLOR = f'$if({st.off("filament")} | {F("fil")}="", {STATE_COLOR[1:-1]}, {F("fil")})$'
SHOWS_PCT = f'{F("active")}="true" | {S}="finish" | {S}="failed"'
FH = st("size.fit_height")
# Two layouts. Wide (2x1-shaped): picture left, text and bar to its right. Tall (about 2x2 and taller): picture
# top left with the big % and state beside it, then the job, time and layer across the full width, bar at the bottom.
TALL = f'{Ht} > ({UNIT})/{FH}*1.4'
WIDE_ONLY, TALL_ONLY = TALL, f'({TALL})=0'     # "hidden when" conditions


def picture(size, title, anchor):
    # The key sits in the path (img/bambu/<key>/) and the picture version is the file name, so the address
    # has no query string; plain text between formulas, not +.
    return visible(NOPIC, bind({
        "internal_type": "BitmapModule", "internal_title": "Picture", "bitmap_mode": "BITMAP",
        "bitmap_scale_mode": "CENTER_FIT", "bitmap_width": 100, "bitmap_height": 100, "position_anchor": anchor},
        bitmap_bitmap=f'$gv(bi)$p${F("pic_v")}$.png', bitmap_width=f"${size}$", bitmap_height=f"${size}$"),
        title, position_anchor=anchor)


def job_text(w, sz):
    return text(f'$if({NODATA}, {st("text.offline")}, {F("task")}="", {st("text.no_job")}, {F("task")})$',
                U(sz("task")), st.color("task"), "Job name", f"${w}$")


def pct_text(sz):
    return visible(f'({SHOWS_PCT})=0', text(f'${F("pct")} + "%"$', U(sz("pct")), STATE_COLOR, "Percent"), "Percent shown")


def state_text(w, sz):
    return text(f'${F("label")}$', U(sz("label")), STATE_COLOR, "State", f"${w}$")


def detail_lines(w, sz):
    line = text(f'$if({F("stale")}="true", "As of " + {F("relay_age_min")} + "m ago", {F("line")})$',
                U(sz("line")), st.color("line"), "Time left", f"${w}$")
    error = text(f'${F("error")}$', U(sz("extra")), st.color("error"), "Error", f"${w}$")
    layer = text(f'${F("layer")}$', U(sz("extra")), st.color("dim"), "Layer", f"${w}$")
    return [visible(f'{NODATA} | {F("line")}=""', line, "Time line"),
            visible(f'{F("error")}=""', error, "Error line"),
            visible(f'{st.off("layer")} | {F("error")}!="" | {F("layer")}=""', layer, "Layer line")]


def bar_at(x, w, y_from_bottom):
    b = visible(f'{st.off("bar")} | ({SHOWS_PCT})=0', {
        "internal_type": "OverlapLayerModule", "internal_title": "Bar", "position_anchor": "BOTTOMLEFT",
        "viewgroup_items": [
            rect("Track", f"${w}$", U(st("size.bar")), U(f'{st("size.bar")}/2'), st.color("track"),
                 position_anchor="CENTERLEFT"),
            rect("Fill", f'$({w})*{F("pct")}/100$', U(st("size.bar")), U(f'{st("size.bar")}/2'), BAR_COLOR,
                 position_anchor="CENTERLEFT"),
        ]}, "Bar shown", position_anchor="BOTTOMLEFT")
    return bind(b, position_offset_x=f"${x}$", position_offset_y=f"${y_from_bottom}$")


def stack(title, items, x, y):
    return bind({"internal_type": "StackLayerModule", "internal_title": title, "config_stacking": "VERTICAL_LEFT",
                 "position_anchor": "TOPLEFT", "viewgroup_items": items}, position_offset_x=f"${x}$",
                position_offset_y=f"${y}$")


# --- wide: everything in a 2x1-shaped band (BH tall), centred
ws = lambda k: st("size." + k)
BH = f'if({Ht} < ({UNIT})/{FH}, {Ht}, ({UNIT})/{FH})'
Y0 = f'(({Ht}) - ({BH}))/2'
PIC = f'({BH})*{st("size.pic")}'
X = f'{Wd}*{MX} + if({NOPIC}, 0, {PIC} + {UNIT}*{st("size.gap")})'
TW = f'{Wd}*(1 - {MX}) - ({X})'
w_pic = bind(picture(PIC, "Picture shown", "CENTERLEFT"), position_offset_x=f"${Wd}*{MX}$")
w_status = bind({"internal_type": "StackLayerModule", "internal_title": "Percent and state",
                 "config_stacking": "HORIZONTAL_BOTTOM", "viewgroup_items": [
                     bind(pct_text(ws), position_padding_right=U(st("size.gap"))), state_text(TW, ws)]})
# Top row: job name, and "Updated 1:42 PM" (when the Pi last read the printer) on the right.
w_upd = visible(f'{st.off("updated")} | {NODATA}',
                text(f'${st("text.updated")} + {F("upd")}$', U(ws("upd")), st.color("dim"), "Updated",
                     f"$({TW})*0.38$", text_align="RIGHT"), "Updated shown")
w_top = {"internal_type": "StackLayerModule", "internal_title": "Job and updated", "config_stacking": "HORIZONTAL_BOTTOM",
         "viewgroup_items": [job_text(f"if({st.off('updated')}, {TW}, ({TW})*0.62)", ws), w_upd]}
w_info = stack("Job", [w_top, visible(NODATA, w_status, "State line"), *detail_lines(TW, ws)],
               X, f'{Y0} + ({BH})*{st("size.margin_top")}')
w_bar = bar_at(X, TW, f'{Y0} + ({BH})*{st("size.margin_bottom")}')
wide = visible(WIDE_ONLY, {"internal_type": "OverlapLayerModule", "internal_title": "Wide layout",
                           "viewgroup_items": [w_pic, w_info, w_bar]}, "Wide (2x1)")

# --- tall
ts = lambda k: st("tall." + k)
TM = f'{Ht}*{st("tall.margin_top")}'
TP = f'if({Ht}*{st("tall.pic")} < {Wd}*{st("tall.pic_max_w")}, {Ht}*{st("tall.pic")}, {Wd}*{st("tall.pic_max_w")})'
TX = f'{Wd}*{MX} + if({NOPIC}, 0, {TP} + {UNIT}*{st("size.gap")})'
TTW = f'{Wd}*(1 - {MX}) - ({TX})'
FW = f'{Wd}*(1 - 2*{MX})'
t_pic = bind(picture(TP, "Picture shown", "TOPLEFT"), position_offset_x=f"${Wd}*{MX}$", position_offset_y=f"${TM}$")
t_side = stack("Percent and state", [pct_text(ts), visible(NODATA, state_text(TTW, ts), "State shown")], TX, TM)
t_info = stack("Job", [job_text(FW, ts), *detail_lines(FW, ts)], f'{Wd}*{MX}',
               f'{TM} + if({NOPIC}, ({UNIT})*{st("tall.no_pic_gap")}, {TP}) + ({UNIT})*{st("size.gap")}')
t_bar = bar_at(f'{Wd}*{MX}', FW, f'{Ht}*{st("tall.margin_bottom")}')
tall = visible(TALL_ONLY, {"internal_type": "OverlapLayerModule", "internal_title": "Tall layout",
                           "viewgroup_items": [t_pic, t_side, t_info, t_bar]}, "Tall (2x2)")
card = rect("Card", f"${Wd}$", f"${Ht}$", f'${Wd}*{st("size.corner")}$', st.color("card"), position_anchor="CENTER")


def thumbnail(w=1024, h=1024, aspect=0.5):
    from PIL import Image, ImageDraw, ImageFont
    c, s = st.get("colors"), st.get("size")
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
    cw = w * 0.94
    ch = cw * aspect
    x0, y0 = (w - cw) / 2, (h - ch) / 2
    u = min(cw, ch * s["fit_height"])
    d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=cw * s["corner"], fill=rgb(c["card"]))
    bh = min(ch, u / s["fit_height"])        # the 2x1-shaped band the layout lives in
    y0, ch = y0 + (ch - bh) / 2, bh
    p = ch * s["pic"]
    px, py = x0 + cw * s["margin_x"], y0 + (ch - p) / 2
    x = px
    if st.get("show.pic"):
        d.rounded_rectangle([px, py, px + p, py + p], radius=p * 0.08, fill="#3a4157")   # stand-in for the plate picture
        d.polygon([(px + p * .3, py + p * .72), (px + p * .5, py + p * .28), (px + p * .7, py + p * .72)], fill=rgb(c["printing"]))
        x = px + p + u * s["gap"]
    y = y0 + ch * s["margin_top"]
    col = rgb(c["printing"])
    d.text((x, y), "Benchy", fill=rgb(c["task"]), font=font(u * s["task"]))
    if st.get("show.updated"):
        d.text((x0 + cw * (1 - s["margin_x"]), y + u * (s["task"] - s["upd"]) * 0.9), "Updated 1:42 PM", anchor="ra",
               fill=rgb(c["dim"]), font=font(u * s["upd"]))
    y += u * s["task"] * 1.2
    d.text((x, y), "42%", fill=col, font=font(u * s["pct"]))
    lx = x + d.textlength("42%", font=font(u * s["pct"])) + u * s["gap"]
    d.text((lx, y + u * (s["pct"] - s["label"]) * 0.8), "Printing", fill=col, font=font(u * s["label"]))
    y += u * s["pct"] * 1.15
    d.text((x, y), "1h 23m left · 3:23 PM", fill=rgb(c["line"]), font=font(u * s["line"])); y += u * s["line"] * 1.2
    d.text((x, y), "Layer 120 of 300", fill=rgb(c["dim"]), font=font(u * s["extra"]))
    bw, bh = x0 + cw * (1 - s["margin_x"]) - x, u * s["bar"]
    by = y0 + ch - ch * s["margin_bottom"] - bh
    d.rounded_rectangle([x, by, x + bw, by + bh], radius=bh / 2, fill=rgb(c["track"]))
    d.rounded_rectangle([x, by, x + bw * 0.42, by + bh], radius=bh / 2, fill="#E8742A" if st.get("show.filament") else col)
    return img


if __name__ == "__main__":
    preset = write_kwgt(
        HERE / "bambu.kwgt", "Bambu printer", "Print job, progress, time left and errors; tap opens Bambu Handy",
        {"bx": {"index": 0, "type": "TEXT", "title": "Relay feed (private key, don't share)", "value": RELAY + "bambu?key=" + READ_KEY},
         "bi": {"index": 1, "type": "TEXT", "title": "Relay picture (private key, don't share)", "value": RELAY + "img/bambu/" + READ_KEY + "/"},
         "st": {"index": 2, "type": "TEXT", "title": "Style URL (edit the file on GitHub)", "value": st.url}},
        [card, wide, tall],
        # tap: refresh the numbers from the relay (works on any network), then open Bambu Handy
        [{"type": "SINGLE_TAP", "action": "KUSTOM_ACTION", "kustom_action": "TEXT_UPDATE"},
         {"type": "SINGLE_TAP", "action": "OPEN_LINK", "url": f'${st("tap_url")}$'}],
        jpeg(thumbnail()), features="DOWNLOAD")
    print("formulas checked:", check(preset))
    thumbnail().save(HERE / "preview.png")
    print("wrote", HERE / "bambu.kwgt")
