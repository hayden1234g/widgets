"""Alarm widget, 1x1: the phone's next alarm (from any alarm app), centered: a small label, the time,
the day, and the countdown on their own short lines. Tap opens the Clock app's Alarms tab. Look and tap target are live from alarm/alarm.style.json on GitHub.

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
time_line = text(
    f'$if({ON}, df(h:mm, {A}), {st("text.none")})$'
    f'$if({ON}, "[s=" + {st("size.ampm")} + "] " + df(a, {A}) + "[/s]", "")$',
    U(f'if({ON}, {st("size.time")}, {st("size.sub")}*1.5)'),
    f'$if({ON}, {st("colors.time")}, {st("colors.dim")})$', "Time")

LINE_W = W(f"1 - 2*{MX}")
small = lambda key, expr, title: visible(
    f'si(alarmon)=0 | {st.off(key)}',
    text(f"${expr}$", U(st("size.sub")), st.color("sub"), title, LINE_W, text_align="CENTER"), title + " line")

stack = {
    "internal_type": "StackLayerModule", "internal_title": "Alarm", "config_stacking": "VERTICAL_CENTER",
    "position_anchor": "CENTER", "viewgroup_items": [
        visible(st.off("label"), text(f'${st("text.label")}$', U(st("size.label")), st.color("label"), "Label",
                                      LINE_W, text_align="CENTER"), "Label line"),
        time_line,
        small("day", DAY, "Day"),
        small("countdown", f'"in " + {COUNTDOWN}', "Countdown"),
    ]}

card = rect("Card", "$si(rwidth)$", "$si(rheight)$", W(st("size.corner")), st.color("card"), position_anchor="CENTER")


def font(px):
    from PIL import ImageFont
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            pass
    return ImageFont.load_default(px)


def thumbnail(w=1024, h=1024):
    from PIL import Image, ImageDraw
    c, s = st.get("colors"), st.get("size")
    rgb = lambda v: "#" + v[3:]
    img = Image.new("RGB", (w, h), "#2f3542")
    d = ImageDraw.Draw(img)
    cw = ch = w * 0.6
    x0, y0 = (w - cw) / 2, (h - ch) / 2
    u = min(cw, ch * s["fit_height"])
    f = lambda k, mul=1: font(int(u * s[k] * mul))
    lh = lambda k, mul=1: u * s[k] * mul * 1.17
    d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=cw * s["corner"], fill=rgb(c["card"]))
    mid = x0 + cw / 2
    lines = [("Alarm", "label", "label"), (None, "time", "time"), ("Tomorrow", "sub", "sub"), ("in 7h 12m", "sub", "sub")]
    y = y0 + (ch - sum(lh(k) for _, k, _ in lines)) / 2
    for t, k, col in lines:
        if t is None:
            big, am = f("time"), f("time", s["ampm"])
            tw = d.textlength("6:45 ", font=big) + d.textlength("AM", font=am)
            x = mid - tw / 2
            d.text((x, y), "6:45", fill=rgb(c["time"]), font=big)
            d.text((x + d.textlength("6:45 ", font=big), y + u * s["time"] * (1 - s["ampm"]) * 0.75), "AM",
                   fill=rgb(c["time"]), font=am)
        else:
            d.text((mid - d.textlength(t, font=f(k)) / 2, y), t, fill=rgb(c[col]), font=f(k))
        y += lh(k)
    return img


if __name__ == "__main__":
    preset = write_kwgt(
        HERE / "alarm.kwgt", "Next alarm", "1x1. Next alarm from any alarm app; tap opens the Alarms tab. Look is live from GitHub",
        {"st": {"index": 0, "type": "TEXT", "title": "Style URL (edit the file on GitHub)", "value": st.url}},
        [card, stack],
        [{"type": "SINGLE_TAP", "action": "OPEN_LINK", "url": f'${st("tap_url")}$'}],
        jpeg(thumbnail()), features="ALARM DOWNLOAD")
    print("formulas checked:", check(preset))
    print("wrote", HERE / "alarm.kwgt")
