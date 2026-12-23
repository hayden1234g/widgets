"""Light dashboard widget (3 wide x 4 tall): one room at a time, up to 8 lights as tiles.

Top: ‹ Room name ›, then "3 of 7 on", a dot for each room, and an All off button. Below, a 2 x 4 grid of
tiles: the light's name and "45%" / "Off" / "Offline", tinted with the light's own color while it's on.
Tap a tile to toggle that light; tap the arrows to change rooms; tap the room name to refresh.

Pin: the widget's `pin` global (KWGT editor > Globals) locks it to one room (1 = the first room in the list)
and hides the arrows, so one copy per room can go in a launcher's widget stack and be swiped through.
KWGT itself can't see swipes. Blank = arrows.

How a tap gets to the light: KWGT Flows (taps can't make web requests otherwise). The tap runs a flow that
POSTs "t:<light>" to the relay (/cmd/lights, with the lights control key), the Pi picks it up within a few
seconds (relay/push.sh) and asks Home Assistant to toggle it. The tile flips right away (global `busy`), and the
flow reads the fresh states back 5 s later. A second flow reads the states every minute and on load.
Room list: relay/lights.jinja (live from GitHub). Look: lights/lights.style.json (live from GitHub).
Run:  python lights/build.py  -> lights/lights.kwgt   (needs relay/read.key and relay/control.key)
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from kustom import Style, bind, text, visible, rect, write_kwgt, check, jpeg  # noqa: E402

RELAY = "https://widgets.hayden1234g.workers.dev/"
READ_KEY = (HERE.parent / "relay" / "read.key").read_text().strip()
CONTROL_KEY = (HERE.parent / "relay" / "control.key").read_text().strip()
st = Style(HERE / "lights.style.json", "lights/lights.style.json")
TILES = 8
COLS = 2

Wd, Ht = "si(rwidth)", "si(rheight)"
UNIT = f'if({Wd} < {Ht}*{st("size.fit")}, {Wd}, {Ht}*{st("size.fit")})'
U = lambda e: f"$({UNIT})*({e})$"
J = lambda path: f'tc(json, gv(lj), {path})'               # path is a formula fragment giving ".a.b"
R = 'if(gv(pin)="", gv(room), gv(pin) - 1)'                  # the room shown, 0-based
RP = lambda field: J(f'".r" + ({R}) + ".{field}"')            # a field of the room shown
LP = lambda i, field: J(f'".r" + ({R}) + ".l{i}.{field}"')    # a field of light i in the room shown
NROOMS = J('".n"')
LOADING = 'gv(lj)=""'

# ---- layout: header band, then a 2 x 4 grid of tiles
MX = f'{Wd}*{st("size.margin_x")}'
GAP = f'{Wd}*{st("size.gap")}'
# Grid (2 columns) or list (one light per row). Style `cols`: 1 or 2 forces one; 0 = list when the widget is
# narrow (width under 0.6 x height), where two columns left room for about one letter of each name.
ONE = f'if({st("cols")}=1, 1, {st("cols")}=2, 0, {Wd} < {Ht}*0.6)'
HH = f'{Ht}*if({ONE}, {st("size.header_list")}, {st("size.header")})'
ROW1 = f'({HH})*if({ONE}, 0.5, 0.56)'
GY = HH
GH = f'{Ht} - ({HH}) - {Ht}*{st("size.margin_bottom")}'
SUB = f'{st("size.sub")}*if({ONE}, 1.3, 1)'       # the small header text, bigger in list mode
ROWS = TILES // COLS
TW = f'if({ONE}, {Wd} - 2*({MX}), ({Wd} - 2*({MX}) - ({GAP}))/{COLS})'
TH = f'if({ONE}, (({GH}) - {TILES - 1}*({GAP}))/{TILES}, (({GH}) - {ROWS - 1}*({GAP}))/{ROWS})'


def flow(fid, name, triggers, actions):
    return {"id": fid, "name": name,
            "t": [{"id": f"T{n}", "type": t, "params": p} for n, (t, p) in enumerate(triggers, 1)],
            "a": [{"id": f"A{n}", "type": t, "params": p} for n, (t, p) in enumerate(actions, 1)]}


READ_BACK = [("A_WGET", {"uri": "$gv(lx)$", "method": "GET"}),
             ("A_GLOBAL", {"global": "lj", "store_mode": "TEXT"}),
             ("A_FORMULA", {"formula": "-"}),
             ("A_GLOBAL", {"global": "busy"})]
NEXT = f'$if({NROOMS}="", 0, gv(room) + 1 >= {NROOMS}, 0, gv(room) + 1)$'
PREV = f'$if({NROOMS}="", 0, gv(room) <= 0, {NROOMS} - 1, gv(room) - 1)$'
FLOWS = [
    # tap a tile / All off: #trigger is the command, "t:light.x" or "o:light.a,light.b"
    flow("FLcmd001", "Send light command", [("T_MANUAL", {})], [
        ("A_FORMULA", {"formula": "$#trigger$"}),
        ("A_GLOBAL", {"global": "busy"}),
        ("A_WGET", {"uri": "$gv(lc)$&do=$#trigger$", "method": "POST",
                    "data_type": "application/x-www-form-urlencoded", "data": "do=$#trigger$"}),
        ("A_DELAY", {"delay_unit": "5"}),
        *READ_BACK]),
    flow("FLread01", "Read light states",
         [("T_ONCE", {}), ("T_CRON", {"cron_string": "* * * * *"}), ("T_MANUAL", {})], READ_BACK),
    flow("FLnext01", "Next room", [("T_MANUAL", {})], [("A_FORMULA", {"formula": NEXT}), ("A_GLOBAL", {"global": "room"})]),
    flow("FLprev01", "Previous room", [("T_MANUAL", {})], [("A_FORMULA", {"formula": PREV}), ("A_GLOBAL", {"global": "room"})]),
]
tap_flow = lambda fid, arg=None: [{"type": "SINGLE_TAP", "action": "TRIGGER_FLOW", "flow_id": fid,
                                   **({"switch_text": arg} if arg else {})}]


def at(module, x, y):
    return bind(module, position_offset_x=f"${x}$", position_offset_y=f"${y}$")


# ---- header
NO_ARROWS = f'gv(pin)!="" | {LOADING} | {NROOMS} <= 1'


def arrow(glyph, fid, anchor, title):
    box = {"internal_type": "OverlapLayerModule", "internal_title": title, "position_anchor": anchor,
           "internal_events": tap_flow(fid), "viewgroup_items": [
               rect("Tap area", f"${Wd}*0.2$", f"${ROW1}$", "$0$", "#00000000"),
               text(glyph, U(st("size.title") + " * 1.5"), st.color("arrow"), "Arrow")]}
    return visible(NO_ARROWS, box, title + " shown", position_anchor=anchor)


TITLE_TXT = (f'$if({LOADING}, {st("text.loading")}, {RP("name")}="", "No room " + gv(pin), {RP("name")})$')
title = {"internal_type": "OverlapLayerModule", "internal_title": "Room name (tap refreshes)", "position_anchor": "TOP",
         "internal_events": tap_flow("FLread01"), "viewgroup_items": [
             rect("Tap area", f"${Wd}*0.58$", f"${ROW1}$", "$0$", "#00000000"),
             text(TITLE_TXT, U(st("size.title") + f" * if({ONE}, 1.15, 1)"), st.color("title"), "Room name", f"${Wd}*0.58$", text_align="CENTER",
                  text_family="kfile://org.kustom.provider/fonts/Roboto-Bold.ttf")]}

OFFING = 'tc(cut, gv(busy), 2)="o:"'
COUNT_TXT = (f'$if({LOADING}, "", {OFFING}, {st("text.turning_off")}, '
             f'gv(lj)!="" & tc(json, gv(lj), ".stale")="true", "As of " + tc(json, gv(lj), ".relay_age_min") + "m ago", '
             f'{RP("on")} + " of " + {RP("t")} + {st("text.lights_on")})$')
count = visible(f'{st.off("count")} | {LOADING}',
                text(COUNT_TXT, U(SUB), st.color("sub"), "Lights on", f"${Wd}*0.4$"),
                "Lights on shown", position_anchor="TOPLEFT")
# one dot per room (up to 8), the room shown in white
DOTS = "$" + " + ".join(f'if({k} < {NROOMS}, if({k} = ({R}), "[c=" + {st("colors.dot_now")} + "]●[/c]", '
                        f'"[c=" + {st("colors.dot_other")} + "]●[/c]"), "")' for k in range(8)) + "$"
dots = visible(f'{st.off("dots")} | {LOADING} | {NROOMS} <= 1',
               text(DOTS, U(SUB), st.color("dot_other"), "Room dots", text_align="CENTER"),
               "Room dots shown", position_anchor="TOP")
alloff = visible(f'{st.off("alloff")} | {LOADING} | {RP("on")} < 1', {
    "internal_type": "OverlapLayerModule", "internal_title": "All off", "position_anchor": "TOPRIGHT",
    "internal_events": tap_flow("FLcmd001", f'$"o:" + {RP("ids")}$'), "viewgroup_items": [
        rect("Button", f"${Wd}*if({ONE}, 0.32, 0.24)$", U(SUB + " * 2"), U(SUB), st.color("alloff_bg")),
        text(f'${st("text.all_off")}$', U(SUB), st.color("alloff_text"), "All off text")]},
    "All off shown", position_anchor="TOPRIGHT")
SUB_Y = f'if({ONE}, {ROW1}, ({ROW1}) + (({HH}) - ({ROW1}) - ({UNIT})*({SUB})*2)/2)'
DOTS_Y = f'if({ONE}, ({ROW1}) + ({UNIT})*({SUB})*2.25, ({SUB_Y}) + ({UNIT})*({SUB})*0.5)'


# ---- tiles
def tile(i):
    col, row = i % COLS, i // COLS
    LIST = f'({ONE})=1'
    ID = LP(i, "id")
    RAW = LP(i, "on")
    ON = f'if(gv(busy)="t:" + {ID}, if({RAW}=1, 0, 1), {RAW})'   # flips at once while the tap is on its way
    COLOR = LP(i, "c")
    bg = f'$if({ON}=1, if({COLOR}="", {st("colors.tile_on")}, {LP(i, "ct")}), {st("colors.tile_off")})$'
    lamp = f'$if({ON}=1, if({COLOR}="", {st("colors.lamp_on")}, {COLOR}), {st("colors.lamp_off")})$'
    B = LP(i, "b")
    state = (f'$if({RAW}=-1, {st("text.offline")}, {ON}=1, '
             f'if({st.off("brightness")} | {B} < 0 | gv(busy)="t:" + {ID}, {st("text.on")}, {B} + "%"), {st("text.off")})$')
    state_color = f'$if({RAW}=-1, {st("colors.offline")}, {ON}=1, {st("colors.state_on")}, {st("colors.state_off")})$'
    name_color = f'$if({ON}=1, {st("colors.name_on")}, {st("colors.name_off")})$'
    pad = f'({TH})*if({LIST}, 0.3, 0.22)'
    lamp_d = f'({TH})*if({LIST}, {st("size.list_lamp")}, {st("size.lamp")})'
    txt_x = f'{pad} + {lamp_d} + ({TH})*if({LIST}, 0.3, 0.18)'
    name = f'${LP(i, "n")}$'
    # grid: name over state; list: name on the left, state on the right
    words = visible(LIST, {
        "internal_type": "StackLayerModule", "internal_title": "Name and state", "config_stacking": "VERTICAL_LEFT",
        "position_anchor": "CENTERLEFT", "viewgroup_items": [
            text(name, f'$({TH})*{st("size.name")}$', name_color, "Name", f"$({TW}) - ({txt_x}) - {pad}*0.5$"),
            text(state, f'$({TH})*{st("size.state")}$', state_color, "State")]}, "Grid text", position_anchor="CENTERLEFT")
    list_name = visible(f'({LIST})=0', text(name, f'$({TH})*{st("size.list_name")}$', name_color, "Name",
                                           f"$({TW}) - ({txt_x}) - ({TH})*1.7$", position_anchor="CENTERLEFT"),
                        "List name", position_anchor="CENTERLEFT")
    list_state = visible(f'({LIST})=0', text(state, f'$({TH})*{st("size.list_state")}$', state_color, "State",
                                            position_anchor="CENTERRIGHT"), "List state", position_anchor="CENTERRIGHT")
    box = {"internal_type": "OverlapLayerModule", "internal_title": f"Tile {i + 1}", "position_anchor": "TOPLEFT",
           # the tap sends "t:<light>" (an offline light just stays offline)
           "internal_events": tap_flow("FLcmd001", f'$"t:" + {ID}$'), "viewgroup_items": [
               rect("Tile", f"${TW}$", f"${TH}$", f'$({TH})*{st("size.tile_corner")}$', bg, position_anchor="TOPLEFT"),
               bind({"internal_type": "ShapeModule", "internal_title": "Lamp", "shape_type": "CIRCLE", "shape_width": 40,
                     "paint_color": "#FFFFFFFF", "position_anchor": "CENTERLEFT"},
                    shape_width=f"${lamp_d}$", paint_color=lamp, position_padding_left=f"${pad}$"),
               bind(words, position_padding_left=f"${txt_x}$"),
               bind(list_name, position_padding_left=f"${txt_x}$"),
               bind(list_state, position_padding_right=f"$({TH})*0.4$")]}
    x = f'{MX} + if({LIST}, 0, {col}*(({TW}) + ({GAP})))'
    y = f'{GY} + if({LIST}, {i}, {row})*(({TH}) + ({GAP}))'
    return at(visible(f'{LOADING} | {ID}=""', box, f"Tile {i + 1} shown", position_anchor="TOPLEFT"), x, y)


card = rect("Card", f"${Wd}$", f"${Ht}$", f'$({UNIT})*{st("size.corner")}$', st.color("card"), position_anchor="CENTER")
ITEMS = [card,
         at(arrow("‹", "FLprev01", "TOPLEFT", "Previous room"), MX, "0"),
         at(arrow("›", "FLnext01", "TOPRIGHT", "Next room"), MX, "0"),
         at(title, "0", "0"),
         at(count, MX, SUB_Y + f' + ({UNIT})*({SUB})*0.5'),
         at(dots, "0", DOTS_Y),
         at(alloff, MX, SUB_Y),
         *[tile(i) for i in range(TILES)]]


def thumbnail(w=768, h=1024):
    from PIL import Image, ImageDraw, ImageFont
    c, s = st.get("colors"), st.get("size")
    rgb = lambda v: "#" + v[3:]
    blend = lambda v, base: tuple(int(int(v[3 + 2 * k:5 + 2 * k], 16) * int(v[1:3], 16) / 255 +
                                      int(base[1 + 2 * k:3 + 2 * k], 16) * (1 - int(v[1:3], 16) / 255)) for k in range(3))

    def font(px):
        for name in ("arial.ttf", "DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(name, int(px))
            except OSError:
                pass
        return ImageFont.load_default()

    img = Image.new("RGB", (w, h), "#2f3542")
    d = ImageDraw.Draw(img)
    u = min(w, h * s["fit"])
    d.rounded_rectangle([0, 0, w, h], radius=u * s["corner"], fill=rgb(c["card"]))
    mx, gap, hh = w * s["margin_x"], w * s["gap"], h * s["header"]
    row1 = hh * 0.56
    d.text((w / 2, row1 / 2), "Living Room", anchor="mm", fill=rgb(c["title"]), font=font(u * s["title"]))
    for g, x, a in (("‹", mx + w * 0.1, "mm"), ("›", w - mx - w * 0.1, "mm")):
        d.text((x, row1 / 2), g, anchor=a, fill=rgb(c["arrow"]), font=font(u * s["title"] * 1.5))
    sy = row1 + (hh - row1) / 2
    d.text((mx, sy), "3 of 7 on", anchor="lm", fill=rgb(c["sub"]), font=font(u * s["sub"]))
    for k in range(4):
        d.ellipse([w / 2 + (k - 1.5) * u * 0.045 - u * 0.012, sy - u * 0.012, w / 2 + (k - 1.5) * u * 0.045 + u * 0.012,
                   sy + u * 0.012], fill=rgb(c["dot_now"] if k == 0 else c["dot_other"]))
    bw, bh = w * 0.24, u * s["sub"] * 2
    d.rounded_rectangle([w - mx - bw, sy - bh / 2, w - mx, sy + bh / 2], radius=bh / 2, fill=rgb(c["alloff_bg"]))
    d.text((w - mx - bw / 2, sy), "All off", anchor="mm", fill=rgb(c["alloff_text"]), font=font(u * s["sub"]))
    gh = h - hh - h * s["margin_bottom"]
    tw, th = (w - 2 * mx - gap) / 2, (gh - 3 * gap) / 4
    demo = [("Ceiling", "#FFFFD27A", "80%"), ("Fan", None, "Off"), ("Love Seat", "#FFFF8A5C", "45%"),
            ("Corner", None, "Off"), ("Front Door", None, "Off"), ("Standing", "#FF8AB4FF", "60%"),
            ("TV Strip", None, "Offline")]
    card_rgb = c["card"][3:]
    for i, (name, col, state) in enumerate(demo):
        x, y = mx + (i % 2) * (tw + gap), hh + (i // 2) * (th + gap)
        on = col is not None
        fill = blend("#4D" + col[3:], "#" + card_rgb) if on else rgb(c["tile_off"])
        d.rounded_rectangle([x, y, x + tw, y + th], radius=th * s["tile_corner"], fill=fill)
        pad, ld = th * 0.22, th * s["lamp"]
        d.ellipse([x + pad, y + th / 2 - ld / 2, x + pad + ld, y + th / 2 + ld / 2], fill=rgb(col if on else c["lamp_off"]))
        tx = x + pad + ld + th * 0.18
        d.text((tx, y + th / 2), name, anchor="ld", fill=rgb(c["name_on" if on else "name_off"]), font=font(th * s["name"]))
        sc = c["offline"] if state == "Offline" else c["state_on" if on else "state_off"]
        d.text((tx, y + th / 2 + th * 0.04), state, anchor="la", fill=rgb(sc), font=font(th * s["state"]))
    return img


if __name__ == "__main__":
    preset = write_kwgt(
        HERE / "lights.kwgt", "Lights", "Room light dashboard: tap a light to toggle it, arrows change rooms",
        {"lj": {"index": 0, "type": "TEXT", "title": "Light states (filled by the flows)", "value": ""},
         "room": {"index": 1, "type": "TEXT", "title": "Room shown (0 = first; the arrows change it)", "value": "0"},
         "pin": {"index": 2, "type": "TEXT", "title": "Pin to room: 1, 2, 3... (blank = arrows)", "value": ""},
         "busy": {"index": 3, "type": "TEXT", "title": "Command on its way (set by the flows)", "value": "-"},
         "lx": {"index": 4, "type": "TEXT", "title": "Relay feed (private key, don't share)", "value": RELAY + "lights?key=" + READ_KEY},
         "lc": {"index": 5, "type": "TEXT", "title": "Relay commands (private key, don't share)",
                "value": RELAY + "cmd/lights?key=" + CONTROL_KEY},
         "st": {"index": 6, "type": "TEXT", "title": "Style URL (edit the file on GitHub)", "value": st.url}},
        ITEMS,
        # a tap on the card itself (between tiles) does nothing, rather than opening the KWGT editor
        [{"type": "SINGLE_TAP", "action": "DISABLED"}],
        jpeg(thumbnail()), features="DOWNLOAD", flows=FLOWS)
    print("formulas checked:", check(preset))
    thumbnail().save(HERE / "preview.png")
    print("wrote", HERE / "lights.kwgt")
