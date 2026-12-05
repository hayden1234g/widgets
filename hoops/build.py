"""Hoops matchup widget (1 wide x 2 tall): this week's chance to win on top, then the 9 categories as
colored rows (green = likely, amber = swing, red = unlikely) with the odds. Tap opens Hoops Assistant.

Data: the widget relay (relay/worker.js on Cloudflare), which the Pi fills from Hoops' /api/widget every
5 min, so it works on any network. The relay's read key (relay/read.key, gitignored) is baked into the
.kwgt, which is also kept out of git.
Look and tap target are live from hoops/hoops.style.json on GitHub.
Run:  python hoops/build.py  -> hoops/hoops.kwgt
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from kustom import Style, bind, text, visible, rect, write_kwgt, check, jpeg  # noqa: E402

RELAY = "https://widgets.hayden1234g.workers.dev/"
READ_KEY = (HERE.parent / "relay" / "read.key").read_text().strip()
st = Style(HERE / "hoops.style.json", "hoops/hoops.style.json")
F = lambda path: f'wg(gv(hx), json, ".{path}")'
Wd, Ht = "si(rwidth)", "si(rheight)"
MX, MT, MB = st("size.margin_x"), st("size.margin_top"), st("size.margin_bottom")
NODATA = f'{F("cats[0].name")}=""'


def extra_text(n):  # spare line n: the feed's extraN if it sends one, else the style's text.extraN
    return f'if({F(f"extra{n}")}="", {st(f"text.extra{n}")}, {F(f"extra{n}")})'


def extra_hidden(n):  # off until show.extraN is 1 in the style file and there is something to say
    return f'{st.off(f"extra{n}")} | ({extra_text(n)})=""'


EXTRA_H = " + ".join(f'if({extra_hidden(n)}, 0, {Wd}*{st("size.extra")}*1.18)' for n in (1, 2))

# Height left for the 9 rows after the margins and the header lines, split evenly.
HEADER = (f'{Wd}*{st("size.win")}*1.18 + if({st.off("sub")}, 0, {Wd}*{st("size.sub")}*1.18) + '
          + EXTRA_H)
ROW_H = f'(({Ht})*(1 - {MT} - {MB}) - ({HEADER}))/9 - {Ht}*{st("size.row_gap")}'
ROW_W = f'{Wd}*(1 - 2*{MX})'
ROW_TXT = (f'if(({ROW_H})*{st("size.row_text")} < {Wd}*{st("size.row_text_max")}, '
           f'({ROW_H})*{st("size.row_text")}, {Wd}*{st("size.row_text_max")})')
PAD = f'{Wd}*{st("size.row_pad")}'


def row(i):
    s = F(f"cats[{i}].state")
    fill = (f'$if({s}="good", {st("colors.good")}, {s}="bad", {st("colors.bad")}, '
            f'{st("colors.swing")})$')
    chunk = rect(f"Chunk {i + 1}", f"${ROW_W}$", f"${ROW_H}$", f'$({ROW_H})*{st("size.row_corner")}$', fill,
                 position_anchor="CENTER")
    name = bind(text(f'${F(f"cats[{i}].name")}$', f"${ROW_TXT}$", st.color("name"), "Category",
                     position_anchor="CENTERLEFT"), position_padding_left=f"${PAD}$")
    pct = visible(st.off("pct"), bind(text(f'${F(f"cats[{i}].pct")}$', f"${ROW_TXT}$", st.color("pct"), "Odds",
                                           position_anchor="CENTERRIGHT"), position_padding_right=f"${PAD}$"),
                  "Odds shown", position_anchor="CENTERRIGHT")
    return bind({"internal_type": "OverlapLayerModule", "internal_title": f"Row {i + 1}",
                 "viewgroup_items": [chunk, name, pct]},
                position_padding_bottom=f'${Ht}*{st("size.row_gap")}$')


win = text(f'$if({NODATA}, "–", {F("win")} + {st("text.win_suffix")})$', f'${Wd}*{st("size.win")}$',
           f'$if({F("win")} >= 50, {st("colors.win_good")}, {st("colors.win_bad")})$', "Win chance",
           f"${ROW_W}$", text_align="CENTER")
sub = visible(st.off("sub"), text(
    f'$if({NODATA}, {st("text.offline")}, {F("stale")}="true", "As of " + {F("relay_age_min")} + "m ago", '
    f'{F("likely")} + " likely · " + {F("swing")} + " swing")$',
    f'${Wd}*{st("size.sub")}$', st.color("sub"), "Likely and swing", f"${ROW_W}$", text_align="CENTER"), "Likely line")
extras = [visible(extra_hidden(n), text(f"${extra_text(n)}$", f'${Wd}*{st("size.extra")}$', st.color("extra"),
                                       f"Spare line {n}", f"${ROW_W}$", text_align="CENTER"), f"Spare line {n} shown")
          for n in (1, 2)]
rows = visible(NODATA, {"internal_type": "StackLayerModule", "internal_title": "Categories",
                        "config_stacking": "VERTICAL_CENTER", "viewgroup_items": [row(i) for i in range(9)]},
               "Categories shown")

stack = bind({"internal_type": "StackLayerModule", "internal_title": "Matchup", "config_stacking": "VERTICAL_CENTER",
              "position_anchor": "TOPLEFT", "viewgroup_items": [win, sub, *extras, rows]},
             position_offset_x=f"${Wd}*{MX}$", position_offset_y=f"${Ht}*{MT}$")
card = rect("Card", f"${Wd}$", f"${Ht}$", f'${Wd}*{st("size.corner")}$', st.color("card"), position_anchor="CENTER")


def thumbnail(w=1024, h=1024, aspect=2.0):
    from PIL import Image, ImageDraw, ImageFont
    c, s = st.get("colors"), st.get("size")
    rgb = lambda v: "#" + v[3:]
    blend = lambda v: tuple(int(int(v[3 + 2 * j:5 + 2 * j], 16) * int(v[1:3], 16) / 255 +
                                int(c["card"][3 + 2 * j:5 + 2 * j], 16) * (1 - int(v[1:3], 16) / 255)) for j in range(3))
    img = Image.new("RGB", (w, h), "#2f3542")
    d = ImageDraw.Draw(img)
    ch = h * 0.94
    cw = ch / aspect
    x0, y0 = (w - cw) / 2, (h - ch) / 2
    d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=cw * s["corner"], fill=rgb(c["card"]))
    font = lambda px: ImageFont.truetype("arial.ttf", int(px))
    cx, y = x0 + cw / 2, y0 + ch * s["margin_top"]
    d.text((cx, y), "63%", fill=rgb(c["win_good"]), font=font(cw * s["win"]), anchor="mt"); y += cw * s["win"] * 1.18
    d.text((cx, y), "5 likely · 2 swing", fill=rgb(c["sub"]), font=font(cw * s["sub"]), anchor="mt")
    y += cw * s["sub"] * 1.18
    rh = (ch * (1 - s["margin_top"] - s["margin_bottom"]) - cw * (s["win"] + s["sub"]) * 1.18) / 9 - ch * s["row_gap"]
    rw = cw * (1 - 2 * s["margin_x"])
    rx = x0 + cw * s["margin_x"]
    tx = min(rh * s["row_text"], cw * s["row_text_max"])
    demo = [("FG%", 81, "good"), ("FT%", 44, "swing"), ("3PTM", 88, "good"), ("PTS", 79, "good"), ("REB", 18, "bad"),
            ("AST", 62, "swing"), ("ST", 91, "good"), ("BLK", 12, "bad"), ("TO", 77, "good")]
    for name, pct, state in demo:
        d.rounded_rectangle([rx, y, rx + rw, y + rh], radius=rh * s["row_corner"], fill=blend(c[state]))
        d.text((rx + cw * s["row_pad"], y + rh / 2), name, fill=rgb(c["name"]), font=font(tx), anchor="lm")
        d.text((rx + rw - cw * s["row_pad"], y + rh / 2), str(pct), fill=rgb(c["pct"]), font=font(tx), anchor="rm")
        y += rh + ch * s["row_gap"]
    return img


if __name__ == "__main__":
    preset = write_kwgt(
        HERE / "hoops.kwgt", "Hoops matchup", "This week's 9 category odds from Hoops Assistant; tap opens it",
        {"hx": {"index": 0, "type": "TEXT", "title": "Relay feed (private key, don't share)", "value": RELAY + "hoops?key=" + READ_KEY},
         "st": {"index": 1, "type": "TEXT", "title": "Style URL (edit the file on GitHub)", "value": st.url}},
        [card, stack],
        # tap: refresh the numbers, then open the relay's read-only page (the feed's `open`, works on any
        # network) unless the style's tap_mode is "tailscale", which opens tap_url (the full app)
        [{"type": "SINGLE_TAP", "action": "KUSTOM_ACTION", "kustom_action": "TEXT_UPDATE"},
         {"type": "SINGLE_TAP", "action": "OPEN_LINK",
          "url": f'$if({st("tap_mode")}="tailscale" | {F("open")}="", {st("tap_url")}, {F("open")})$'}],
        jpeg(thumbnail()), features="DOWNLOAD")
    print("formulas checked:", check(preset))
    thumbnail().save(HERE / "preview.png")
    print("wrote", HERE / "hoops.kwgt")
