"""Productive Day widget (2 wide x 1 tall): today's points in the tier color, the tier name, "N to next
tier", any must-dos still open, and the progress bar with the Decent / Productive / Great lines.
Tap opens Productive Day.

Data: the widget relay (relay/worker.js on Cloudflare), which the Pi fills from Productive Day's
/api/widget every 5 min, so it works on any network (a tap opens the relay's read-only page, also from anywhere).
The relay's read key is baked into the .kwgt, so the .kwgt stays out of git. Look and tap target are live from
pd/pd.style.json on GitHub.
Run:  python pd/build.py  -> pd/pd.kwgt
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from kustom import Style, unit, bind, text, visible, rect, write_kwgt, check, jpeg  # noqa: E402

RELAY = "https://widgets.hayden1234g.workers.dev/"
READ_KEY = (HERE.parent / "relay" / "read.key").read_text().strip()
st = Style(HERE / "pd.style.json", "pd/pd.style.json")
F = lambda path: f'wg(gv(pd), json, ".{path}")'
UNIT = unit(st("size.fit_height"))
U = lambda e: f"${UNIT}*({e})$"
Wd, Ht = "si(rwidth)", "si(rheight)"
MX = st("size.margin_x")
NODATA = f'{F("date")}=""'
T = F("tier")
TIER_COLOR = (f'$if({T}="decent", {st("colors.decent")}, {T}="productive", {st("colors.productive")}, '
              f'{T}="great", {st("colors.great")}, {T}="rest", {st("colors.rest")}, {st("colors.low")})$')
BAR_W = f"{Wd}*(1 - 2*{MX})"


def extra_text(n):  # spare line n: the feed's extraN if it sends one, else the style's text.extraN
    return f'if({F(f"extra{n}")}="", {st(f"text.extra{n}")}, {F(f"extra{n}")})'


def extra(n):  # off until show.extraN is 1 in the style file and there is something to say
    return visible(f'{st.off(f"extra{n}")} | ({extra_text(n)})=""',
                   text(f"${extra_text(n)}$", U(st("size.extra")), st.color("extra"), f"Spare line {n}"),
                   f"Spare line {n} shown")

total = text(f'$if({NODATA}, "–", {F("total")})$', U(st("size.total")), TIER_COLOR, "Points")
info = bind({"internal_type": "StackLayerModule", "internal_title": "Tier and next", "config_stacking": "VERTICAL_LEFT",
             "viewgroup_items": [
                 visible(st.off("label"), text(f'$if({NODATA}, {st("text.offline")}, {F("label")})$',
                                               U(st("size.label")), TIER_COLOR, "Tier"), "Tier line"),
                 visible(f'{st.off("line")} | {NODATA}', text(f'$if({F("stale")}="true", "As of " + {F("relay_age_min")} + "m ago", {F("line")})$', U(st("size.line")), st.color("line"),
                                                              "To next tier"), "Next line"),
                 visible(f'{st.off("must")} | {F("must")}=""', text(f'${F("must")}$', U(st("size.must")),
                                                                    st.color("must"), "Must-dos left"), "Must-do line"),
                 extra(1), extra(2),
             ]}, position_padding_left=U(st("size.gap")))
head = bind({"internal_type": "StackLayerModule", "internal_title": "Score", "config_stacking": "HORIZONTAL_CENTER",
             "position_anchor": "TOPLEFT", "viewgroup_items": [total, info]},
            position_offset_x=f"${Wd}*{MX}$", position_offset_y=f'${Ht}*{st("size.margin_top")}$')


def tick(key):
    return visible(f'{st.off("ticks")} | {NODATA}', bind(
        rect(f"{key} line", U(st("size.tick_w")), U(st("size.tick_h")), "$0$", st.color("tick"),
             position_anchor="CENTERLEFT"),
        position_padding_left=f'$({BAR_W})*{F(key)}/100$'), f"{key} line shown", position_anchor="CENTERLEFT")


bar = visible(f'{st.off("bar")}', {
    "internal_type": "OverlapLayerModule", "internal_title": "Bar", "position_anchor": "BOTTOMLEFT",
    "viewgroup_items": [
        rect("Track", f"${BAR_W}$", U(st("size.bar")), U(f'{st("size.bar")}/2'), st.color("track"),
             position_anchor="CENTERLEFT"),
        rect("Fill", f'$if({NODATA}, 0, ({BAR_W})*{F("fill")}/100)$', U(st("size.bar")), U(f'{st("size.bar")}/2'),
             TIER_COLOR, position_anchor="CENTERLEFT"),
        tick("decent"), tick("productive"), tick("great"),
    ]}, "Bar shown", position_anchor="BOTTOMLEFT")
bar = bind(bar, position_offset_x=f"${Wd}*{MX}$", position_offset_y=f'${Ht}*{st("size.margin_bottom")}$')
card = rect("Card", f"${Wd}$", f"${Ht}$", f'${Wd}*{st("size.corner")}$', st.color("card"), position_anchor="CENTER")


def thumbnail(w=1024, h=1024, aspect=0.5):
    from PIL import Image, ImageDraw, ImageFont
    c, s = st.get("colors"), st.get("size")
    rgb = lambda v: "#" + v[3:]
    img = Image.new("RGB", (w, h), "#2f3542")
    d = ImageDraw.Draw(img)
    cw = w * 0.94
    ch = cw * aspect
    x0, y0 = (w - cw) / 2, (h - ch) / 2
    u = min(cw, ch * s["fit_height"])
    font = lambda k: ImageFont.truetype("arial.ttf", int(u * s[k]))
    d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=cw * s["corner"], fill=rgb(c["card"]))
    x, y = x0 + cw * s["margin_x"], y0 + ch * s["margin_top"]
    tier = rgb(c["productive"])
    d.text((x, y), "134", fill=tier, font=font("total"))
    ix = x + d.textlength("134", font=font("total")) + u * s["gap"]
    lines = [("Productive", "label", tier), ("66 to Great", "line", rgb(c["line"])), ("Meds left", "must", rgb(c["must"]))]
    block = sum(u * s[k] * 1.17 for _, k, _ in lines)
    iy = y + (u * s["total"] * 1.17 - block) / 2
    for t, k, col in lines:
        d.text((ix, iy), t, fill=col, font=font(k)); iy += u * s[k] * 1.17
    bw, bh = cw * (1 - 2 * s["margin_x"]), u * s["bar"]
    by = y0 + ch - ch * s["margin_bottom"] - bh
    d.rounded_rectangle([x, by, x + bw, by + bh], radius=bh / 2, fill=rgb(c["track"]))
    d.rounded_rectangle([x, by, x + bw * 0.536, by + bh], radius=bh / 2, fill=tier)
    th = u * s["tick_h"]
    for p in (32, 48, 80):
        tx = x + bw * p / 100
        d.rectangle([tx, by + bh / 2 - th / 2, tx + u * s["tick_w"], by + bh / 2 + th / 2], fill=rgb(c["tick"]))
    return img


if __name__ == "__main__":
    preset = write_kwgt(
        HERE / "pd.kwgt", "Productive Day", "Today's points, tier and progress bar; tap opens Productive Day",
        {"pd": {"index": 0, "type": "TEXT", "title": "Relay feed (private key, don't share)", "value": RELAY + "pd?key=" + READ_KEY},
         "st": {"index": 1, "type": "TEXT", "title": "Style URL (edit the file on GitHub)", "value": st.url}},
        [card, head, bar],
        # tap: refresh the numbers, then open the relay's read-only page (the feed's `open`, works on any
        # network) unless the style's tap_mode is "tailscale", which opens tap_url (the full app)
        [{"type": "SINGLE_TAP", "action": "KUSTOM_ACTION", "kustom_action": "TEXT_UPDATE"},
         {"type": "SINGLE_TAP", "action": "OPEN_LINK",
          "url": f'$if({st("tap_mode")}="tailscale" | {F("open")}="", {st("tap_url")}, {F("open")})$'}],
        jpeg(thumbnail()), features="DOWNLOAD")
    print("formulas checked:", check(preset))
    thumbnail().save(HERE / "preview.png")
    print("wrote", HERE / "pd.kwgt")
