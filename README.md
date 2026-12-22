# widgets

KWGT home-screen widgets built from code. Each one is imported into KWGT **once**. After that, its
look (colors, sizes, which lines show, labels, tap target) is read live from a style JSON in this repo,
so restyling is an edit + push, never a re-download. Values in the style file are also baked into the
`.kwgt` as fallbacks for when the phone is offline.

Changes reach the phone on KWGT's next web refresh (KWGT settings, ~15–30 min) plus up to 5 min of
GitHub's raw-file cache.

| Widget | Shows | Style file |
|---|---|---|
| [alarm](alarm/) | 1×1. The next alarm from any alarm app: time, day, countdown, centered on short lines. Tap opens the Clock app's Alarms tab. | [`alarm/alarm.style.json`](alarm/alarm.style.json) |
| [bambu](bambu/) | 2×1. The Bambu printer's job: picture (plate preview, or the camera still once a print ends), job name, % and state in the state color, time left and finish time, then the printer's error or the layer, and a progress bar. Tap opens Bambu Handy. Reads the relay with the private key. | [`bambu/bambu.style.json`](bambu/bambu.style.json) |
| [hoops](hoops/) | 1×2. This week's chance to win, then the 9 categories as colored rows (green likely, amber swing, red unlikely) with odds. Tap opens Hoops' view-only link, which works anywhere (style `tap_mode: "tailscale"` opens the full app instead). Reads the relay with a private key, so the `.kwgt` and keys are never committed. | [`hoops/hoops.style.json`](hoops/hoops.style.json) |
| [lights](lights/) | 3×4. One room's lights as up to 8 tiles (name, brightness or Off/Offline, tinted with the light's color while on), "3 of 7 on", a dot per room and an All off button. Tap a tile to toggle it; ‹ › change rooms; tap the room name to refresh. The `pin` global locks a copy to one room for a launcher widget stack. Room list: [`relay/lights.jinja`](relay/lights.jinja). | [`lights/lights.style.json`](lights/lights.style.json) |
| [pd](pd/) | 2×1. Today's Productive Day points in the tier color, the tier, "N to next tier", must-dos still open, and the progress bar with the tier lines. Tap opens Productive Day. Reads its `/api/widget` feed over Tailscale. | [`pd/pd.style.json`](pd/pd.style.json) |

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

## alarm style keys

| Key | What it does |
|---|---|
| `colors.*` | `#AARRGGBB`: `card`, `label`, `time`, `sub` (day + countdown), `dim` ("No alarm set") |
| `size.*` | Fractions of the widget's shorter side: `label`, `time`, `ampm` (relative to time), `sub`, `corner`, `margin_x`; `fit_height` = how much height counts toward the size unit (1 = square) |
| `show.*` | `1`/`0`: `label`, `day`, `countdown` (each on its own line) |
| `text.label`, `text.none` | The label above the time, and what shows when no alarm is set |
| `tap_url` | Where a tap goes. Default opens Google Clock's Alarms tab (`android-app://com.google.android.deskclock#Intent;action=android.intent.action.SHOW_ALARMS;end`). If that ever fails, `android-app://com.google.android.deskclock` just opens Clock |

Android doesn't let widgets list or toggle another app's alarms, so the widget shows the next one only.

## bambu: where the data comes from

Home Assistant's Bambu Lab integration ([ha-bambulab](https://github.com/greghesp/ha-bambulab), from HACS;
Bambu account login works, LAN mode isn't needed) holds the printer's state. Every minute (`BAMBU_INTERVAL`, default 60 s; the other feeds stay at 5 minutes) `relay/push.sh`
on the Pi sends `relay/bambu.jinja` to Home Assistant's `/api/template`, which turns those entities into the
feed (`state`, `label`, `task`, `pct`, `left`, `eta`, `line`, `error`, `layer`, `pic`, …), pushes it to
`/push/bambu`, and pushes the picture to `/push-img/bambu` when it changes. The widget reads `/bambu` and
`/img/bambu` with the read key. Entities are found by their English names, so the printer's name doesn't matter.

Pi setup: put `bambu.jinja` next to `push.sh` in the `widget-relay` container and give it `HA_TOKEN` (a
long-lived token from your Home Assistant profile page) and, if Home Assistant isn't on the same host,
`HA_URL`. Without `HA_TOKEN` the Bambu push is skipped. Offline check: `node relay/test-bambu.mjs`.

The picture is the job's plate preview from Bambu's cloud. Once a print ends it switches to the
integration's *Print snapshot* (a camera still) if that entity works and its interval is set above 0.

## bambu style keys

| Key | What it does |
|---|---|
| `colors.*` | `#AARRGGBB`: `card`; state colors `printing`, `paused`, `done`, `failed`, `idle` (also offline); `task`, `line`, `error`, `dim` (layer), `track` (bar) |
| `size.*` | Fractions of the widget's width: `task`, `pct`, `label`, `line`, `extra` (error/layer), `gap`, `bar`, `corner`; `pic` = picture size as a fraction of the height; margins `margin_x`, `margin_top`, `margin_bottom` |
| `show.*` | `1`/`0`: `pic`, `layer`, `bar`, `updated` ("Updated 1:42 PM" top right: when the Pi last read the printer), `filament` (bar in the filament's color while printing) |
| `text.offline`, `text.no_job`, `text.updated` | Shown when there's no feed, or no job name |
| `tap_url` | Not used any more: a tap refreshes, then opens Bambu Handy with KWGT's Launch App action (baked into the `.kwgt`), because a link to the app did nothing on the phone |

## lights: how a tap reaches a light

KWGT can't make a web request from a tap, but a tap can run a KWGT **Flow**, and flows can. A tile's tap runs
the flow "Send light command", which POSTs `t:<light>` (All off: `o:<light>,<light>,...`) to the relay's
`/cmd/lights` with the lights control key (`relay/control.key`, gitignored; it can only queue light taps). The
tile flips at once while the command is on its way. `relay/push.sh` on the Pi checks the queue every
`LIGHTS_POLL` seconds (default 3), toggles the light in Home Assistant (only lights on the room list; taps more
than a minute old are dropped), then pushes fresh states to `/push/lights`. The flow reads them back 5 s after
the tap, and another flow reads them every minute and when the widget loads.

The room list lives at the top of `relay/lights.jinja`. `push.sh` downloads it from GitHub every 10 minutes,
so adding or moving a light is an edit on GitHub: no re-import, nothing on the Pi. Up to 8 lights a room.

Stacks: KWGT widgets can't see swipes. To swipe between rooms, put one copy of the widget per room in a launcher
widget stack and set each copy's `pin` global (KWGT editor > Globals) to its room number (1 = first room).

Offline test: `node relay/test-lights.mjs`.

## lights style keys

| Key | What it does |
|---|---|
| `colors.*` | `#AARRGGBB`: `card`, `title`, `sub`, `arrow`, room dots `dot_now` / `dot_other`, tiles `tile_off`, `tile_on` (a light with no color, like Atlas), lamp dot `lamp_on` / `lamp_off`, `name_on` / `name_off`, `state_on` / `state_off`, `offline`, `alloff_bg` / `alloff_text` |
| `size.*` | `header` (fraction of the height), `title`, `sub` (fractions of the width), `name`, `state`, `lamp`, `tile_corner` (fractions of a tile's height), `gap`, `corner`, `margin_x`, `margin_bottom`; `fit` = width/height the text is sized for |
| `show.*` | `1`/`0`: `dots`, `count` ("3 of 7 on"), `alloff`, `brightness` ("45%" instead of "On") |
| `text.*` | `loading`, `offline`, `on`, `off`, `all_off`, `turning_off`, `lights_on` |

## Roundnet sync (same Worker, separate storage)

`relay/worker.js` also serves sync for Nathan's Roundnet Ranking Report (https://roundweb.github.io/roundnet-rankings/)
at `https://widgets.hayden1234g.workers.dev/roundnet/blob`, in place of jsonblob.com. Same calls jsonblob took:
`POST /roundnet/blob` makes a link (201 + `Location`), `GET`/`PUT /roundnet/blob/<id>` read and save it. The id
(32 random hex characters) is the only key, so the link is private. Links are kept in the relay's Durable Object under `rn/<id>`
keys (no new class, so no migration); the sync routes only touch `rn/` keys. Writes are accepted only from the Roundnet page's origin and
must be the page's own JSON (`app: "roundnets-rankings"`, under 1 MB). Old jsonblob links become `jb<old id>` and are
copied over by the first device that opens one.
