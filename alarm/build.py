"""Alarm widget: the phone's next alarm (from any alarm app), with day and countdown; tap opens the
Clock app's Alarms tab. Look and tap target are live from alarm/alarm.style.json on GitHub.

Android doesn't let widgets list or toggle another app's alarms, so this shows the NEXT alarm only
(si(alarmd) / si(alarmon), Android's next-alarm API).
Run:  python alarm/build.py  -> alarm/alarm.kwgt
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from kustom import Style, unit, bind, text, visible, rect, write_kwgt, check, jpeg  # noqa: E402

st = Style(HERE / "alarm.style.json", "alarm/alarm.style.json")
UNIT = unit(st("size.fit_height"))
U = lambda e: f"${UNIT}*({e})$"
W = lambda e: f"$si(rwidth)*({e})$"
MX = st("size.margin_x")

A = "si(alarmd)"
ON = "si(alarmon)=1"
DAY = (f'if(df(yD, {A})=df(yD), "Today", df(yD, {A})=df(yD, a1d), "Tomorrow", '
       f'tf({A}, D) < 6, df(EEEE, {A}), df("EEE, MMM d", {A}))')
COUNTDOWN = (f'''if(tf({A}, D) >= 1, tf({A}, "D'd 'h'h'"), tf({A}, H) >= 1, tf({A}, "H'h 'm'm'"), '''
             f'''tf({A}, "M'm'"))''')
SUB = (f'if({st.off("day")}, "", {DAY}) + if({st.off("day")} | {st.off("countdown")}, "", " · ") + '
       f'if({st.off("countdown")}, "", "in " + {COUNTDOWN})')

time_line = text(
    f'$if({ON}, df(h:mm, {A}), {st("text.none")})$'
    f'$if({ON}, "[s=" + {st("size.ampm")} + "] " + df(a, {A}) + "[/s]", "")$',
    U(f'if({ON}, {st("size.time")}, {st("size.sub")}*1.5)'),
    f'$if({ON}, {st("colors.time")}, {st("colors.dim")})$', "Time")

stack = bind({
    "internal_type": "StackLayerModule", "internal_title": "Alarm", "config_stacking": "VERTICAL_LEFT",
    "position_anchor": "CENTERLEFT", "viewgroup_items": [
        visible(st.off("label"), text(f'${st("text.label")}$', U(st("size.label")), st.color("label"), "Label",
                                      W(f"1 - 2*{MX}")), "Label line"),
        time_line,
        visible(f'si(alarmon)=0 | ({st.off("day")} & {st.off("countdown")})',
                text(f"${SUB}$", U(st("size.sub")), st.color("sub"), "Day and countdown", W(f"1 - 2*{MX}")),
                "Day and countdown line"),
    ]}, position_offset_x=W(MX))

card = rect("Card", "$si(rwidth)$", "$si(rheight)$", W(st("size.corner")), st.color("card"), position_anchor="CENTER")


def thumbnail(w=1024, h=1024, aspect=0.5):
    from PIL import Image, ImageDraw, ImageFont
    c, s = st.get("colors"), st.get("size")
    rgb = lambda v: "#" + v[3:]
    img = Image.new("RGB", (w, h), "#2f3542")
    d = ImageDraw.Draw(img)
    cw = w * 0.92
    ch = cw * aspect
    x0, y0 = (w - cw) / 2, (h - ch) / 2
    u = min(cw, ch * s["fit_height"])
    f = lambda k, mul=1: ImageFont.truetype("arial.ttf", int(u * s[k] * mul))
    lh = lambda k, mul=1: u * s[k] * mul * 1.17
    d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=cw * s["corner"], fill=rgb(c["card"]))
    x = x0 + cw * s["margin_x"]
    total = lh("label") + lh("time") + lh("sub")
    y = y0 + (ch - total) / 2
    d.text((x, y), "Next alarm", fill=rgb(c["label"]), font=f("label")); y += lh("label")
    d.text((x, y), "6:45", fill=rgb(c["time"]), font=f("time"))
    tw = d.textlength("6:45 ", font=f("time"))
    d.text((x + tw, y + u * s["time"] * (1 - s["ampm"]) * 0.75), "AM", fill=rgb(c["time"]), font=f("time", s["ampm"]))
    y += lh("time")
    d.text((x, y), "Tomorrow · in 7h 12m", fill=rgb(c["sub"]), font=f("sub"))
    return img


if __name__ == "__main__":
    preset = write_kwgt(
        HERE / "alarm.kwgt", "Next alarm", "Next alarm from any alarm app; tap opens the Alarms tab. Look is live from GitHub",
        {"st": {"index": 0, "type": "TEXT", "title": "Style URL (edit the file on GitHub)", "value": st.url}},
        [card, stack],
        [{"type": "SINGLE_TAP", "action": "OPEN_LINK", "url": f'${st("tap_url")}$'}],
        jpeg(thumbnail()), features="ALARM DOWNLOAD")
    print("formulas checked:", check(preset))
    print("wrote", HERE / "alarm.kwgt")
