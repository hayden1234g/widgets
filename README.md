# widgets

KWGT home-screen widgets built from code. Each one is imported into KWGT **once**. After that, its
look (colors, sizes, which lines show, labels, tap target) is read live from a style JSON in this repo,
so restyling is an edit + push, never a re-download. Values in the style file are also baked into the
`.kwgt` as fallbacks for when the phone is offline.

Changes reach the phone on KWGT's next web refresh (KWGT settings, ~15–30 min) plus up to 5 min of
GitHub's raw-file cache.

| Widget | Shows | Style file |
|---|---|---|
| [alarm](alarm/) | The next alarm from any alarm app: time, day, countdown. Tap opens the Clock app's Alarms tab. | [`alarm/alarm.style.json`](alarm/alarm.style.json) |
| [hoops](hoops/) | 1×2. This week's chance to win, then the 9 categories as colored rows (green likely, amber swing, red unlikely) with odds. Tap opens a read-only matchup page served by the relay, which works anywhere (style `tap_mode: "tailscale"` opens the full app instead). Reads the relay with a private key, so the `.kwgt` and keys are never committed. | [`hoops/hoops.style.json`](hoops/hoops.style.json) |
| [pd](pd/) | 2×1. Today's Productive Day points in the tier color, the tier, "N to next tier", must-dos still open, and the progress bar with the tier lines. Tap opens a read-only page of today served by the relay, which works anywhere (style `tap_mode: "tailscale"` opens the app's `tap_url` instead). Reads the relay with a private key. | [`pd/pd.style.json`](pd/pd.style.json) |

Weather lives with its app: [hayden1234g/weather `kwgt/`](https://github.com/hayden1234g/weather/tree/main/kwgt).

## Building

`kustom.py` holds the shared builder (live-style formulas, layers, the `.kwgt` zip with thumbnails,
and a formula checker). Each widget folder has a `build.py`:

```
python alarm/build.py   # -> alarm/alarm.kwgt
```

Re-import is only needed for **structural** changes (a new kind of element). To install: delete the old
`.kwgt` from the phone's Kustom `widgets` folder, open the new file with KWGT, then load it from the
folder icon in the widget's editor.

## Tap pages (relay)

The relay serves each feed as a small read-only page at `/<feed>?key=<read key>&view=page` and puts that
link in the feed as `open` (the full-app link moves to `app`). The widgets open `open` on tap, so a tap
works on any network and nothing on the Pi is exposed. The pages' look is in
[`relay/pages.js`](relay/pages.js) and goes live when Cloudflare redeploys the Worker on push to main.
Check the relay offline with `node relay/test.mjs`.

## Spare lines (hoops and pd)

Each widget has two hidden spare lines, so a new line doesn't need a re-import. Turn one on with
`show.extra1` / `show.extra2` = `1`. It shows the feed's `extra1` / `extra2` field when the app sends one,
otherwise the style's `text.extra1` / `text.extra2`; a line with nothing to show stays hidden. Color is
`colors.extra`, size `size.extra`. In Hoops they sit under the "likely · swing" line and the category rows
shrink to make room; in pd they sit under the must-do line.

## alarm style keys

| Key | What it does |
|---|---|
| `colors.*` | `#AARRGGBB`: `card`, `label`, `time`, `sub` (day + countdown), `dim` ("No alarm set") |
| `size.*` | Fractions of the widget width (shrunk on short widgets): `label`, `time`, `ampm` (relative to time), `sub`, `corner`, `margin_x`; `fit_height` = how much height counts toward the size unit |
| `show.*` | `1`/`0`: `label`, `day`, `countdown` |
| `text.label`, `text.none` | The label above the time, and what shows when no alarm is set |
| `tap_url` | Where a tap goes. Default opens Google Clock's Alarms tab (`android-app://com.google.android.deskclock#Intent;action=android.intent.action.SHOW_ALARMS;end`). If that ever fails, `android-app://com.google.android.deskclock` just opens Clock |

Android doesn't let widgets list or toggle another app's alarms, so the widget shows the next one only.
