"""Shared helpers for building KWGT widgets (.kwgt) from code, with a LIVE style file.

Every widget here is imported into KWGT once. Its look (colors, sizes, show/hide, labels, tap target)
is read at runtime from a style JSON in this repo via raw.githubusercontent.com, so restyling is a
push, not a re-download. The style file's values are also baked in as offline fallbacks.

KWGT format notes (KWGT 3.82, see github.com/sohambagchi/SKILLS kustom docs and the weather repo):
- .kwgt = zip of preset.json + preset_thumb_portrait.jpg + preset_thumb_landscape.jpg (real JPEGs).
  With no width/height in preset_info, KWGT reads the size from the landscape thumb; without the
  thumbs the load fails with "File not found".
- preset_info first, version 13, no width/height (resizable).
- A property becomes a formula via internal_toggles {prop: 10} (an INT) + internal_formulas.
- config_visible exists only on layers (Overlap/Stack), so wrap text/shapes to hide them.
- position_offset_* only works on root children; inside groups use padding.
- Touch: only SINGLE_TAP fires; OPEN_LINK's url is a formula (so the tap target can be live too).
  To open another app use LAUNCH_APP (`launch_app()` below): an OPEN_LINK to android-app://<package> did
  nothing on Hayden's phone, so he had to re-pick "Launch App" by hand after every import.
"""
import json
import time
import uuid
import zipfile
from io import BytesIO
from pathlib import Path

RAW = "https://raw.githubusercontent.com/hayden1234g/widgets/main/"


def lit(v):
    return str(v) if isinstance(v, (int, float)) else '"' + str(v).replace('"', '\\"') + '"'


class Style:
    """Formula pieces that read the live style file (global `st`), falling back to the local copy."""

    def __init__(self, style_file: Path, repo_path: str):
        self.file = Path(style_file)
        self.values = json.loads(self.file.read_text(encoding="utf-8"))
        self.url = RAW + repo_path

    def get(self, path):
        d = self.values
        for k in path.split("."):
            d = d[k]
        return d

    def __call__(self, path):  # formula fragment, no surrounding $
        q = f'wg(gv(st), json, ".{path}")'
        return f'if({q}="", {lit(self.get(path))}, {q})'

    def color(self, key):
        return f"${self('colors.' + key)}$"

    def off(self, key):
        return f"{self('show.' + key)}=0"


def unit(fit_height):
    """The size unit: the widget's width, shrunk when the widget is short (height × fit_height)."""
    return f"if(si(rwidth) < si(rheight)*{fit_height}, si(rwidth), si(rheight)*{fit_height})"


def bind(module, **formulas):
    module.setdefault("internal_toggles", {}).update({k: 10 for k in formulas})
    module.setdefault("internal_formulas", {}).update(formulas)
    return module


def text(expr, size_formula, color_formula, title, width_formula=None, **extra):
    """A text layer. With width_formula it's one line, cut off with … when too long."""
    m = {"internal_type": "TextModule", "internal_title": title, "text_expression": expr,
         "text_size": 30, "paint_color": "#FFFFFFFF", **extra}
    f = {"text_size": size_formula, "paint_color": color_formula}
    if width_formula:
        m.update(text_size_type="FIXED_WIDTH", text_lines=1, text_width=300)
        f["text_width"] = width_formula
    return bind(m, **f)


def visible(hidden_when, child, title, **extra):
    """Wrap a module so it is removed (takes no space) while `hidden_when` is true."""
    return bind({"internal_type": "OverlapLayerModule", "internal_title": title, "viewgroup_items": [child], **extra},
                config_visible=f"$if({hidden_when}, REMOVE, ALWAYS)$")


def rect(title, w, h, corners, color, **extra):
    return bind({"internal_type": "ShapeModule", "internal_title": title, "shape_type": "RECT",
                 "shape_width": 300, "shape_height": 100, "shape_corners": 20, "paint_color": "#FF222222",
                 **extra}, shape_width=w, shape_height=h, shape_corners=corners, paint_color=color)


def launch_app(package, label):
    """Tap event that opens an app's launcher screen (KWGT's "Launch App" action), by package name.
    No activity name is needed: Android picks the package's MAIN/LAUNCHER activity."""
    from urllib.parse import quote
    return {"type": "SINGLE_TAP", "action": "LAUNCH_APP",
            "intent": ("intent:#Intent;action=android.intent.action.MAIN;category=android.intent.category.LAUNCHER;"
                       f"package={package};S.org.kustom.intent.label={quote(label)};end")}


def write_kwgt(out: Path, title, description, globals_list, items, events, thumb_jpeg: bytes, features="", flows=None):
    preset = {
        "preset_info": {
            "title": title, "description": description, "author": "hayden1234g", "id": str(uuid.uuid4()),
            "version": 13, "release": 382621115, "features": features, "pflags": 0, "locked": False,
            "ts": int(time.time() * 1000),
        },
        "preset_root": {"internal_type": "RootLayerModule", "globals_list": globals_list,
                        "internal_events": events, "viewgroup_items": items},
    }
    if flows:
        preset["preset_root"]["internal_flows"] = flows
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("preset.json", json.dumps(preset, ensure_ascii=False, indent=1))
        z.writestr("preset_thumb_portrait.jpg", thumb_jpeg)
        z.writestr("preset_thumb_landscape.jpg", thumb_jpeg)
    return preset


def check(preset):
    """Catch the mistakes that make KWGT silently drop things: non-int toggles, unbalanced formulas."""
    bad, n = [], 0

    def chk(where, s):
        nonlocal n
        n += 1
        if s.count("(") != s.count(")") or s.count("$") % 2 or s.count('"') % 2:
            bad.append((where, s[:140]))

    def walk(m, path):
        for k, v in m.get("internal_toggles", {}).items():
            if not isinstance(v, int):
                bad.append((path, k, v))
            chk(f"{path}.{k}", m["internal_formulas"][k])
        if "text_expression" in m:
            chk(path + ".text", m["text_expression"])
        for e in m.get("internal_events", []):
            chk(path + ".url", e.get("url", ""))
            chk(path + ".switch_text", e.get("switch_text", ""))
        for f in m.get("internal_flows", []):
            for a in f["a"] + f["t"]:
                for k, v in a.get("params", {}).items():
                    if not isinstance(v, str):
                        bad.append((path, f["name"], k, v))
                    chk(f"{path}.flow.{f['name']}.{k}", str(v))
        for c in m.get("viewgroup_items", []):
            walk(c, path + "/" + c.get("internal_title", "?"))

    walk(preset["preset_root"], "root")
    if bad:
        raise SystemExit(f"formula problems: {bad}")
    return n


def jpeg(img):
    out = BytesIO()
    img.convert("RGB").save(out, "JPEG", quality=80)
    return out.getvalue()
