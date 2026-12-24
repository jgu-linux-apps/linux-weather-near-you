# Linux-Weather-Near-You (linux-weather-near-you)

**Current version: 1.0.2 (2026-12-24).**

In Polish the app is called **Pogoda Blisko Ciebie**.

Weather for your **exact coordinates** on Ubuntu GNOME, not for the nearest big city. The app finds your location through the system's GeoClue service and tells you honestly how accurate it is. When the location is rough, it suggests choosing the place by hand. Every value comes from a named source with its fetch time.

Part of the **JGu Linux Apps** series. Created by: JGu · Supported by Claude.

![icon](src/icons/hicolor/scalable/apps/linux-weather-near-you.svg)

## Features (1.0.0)

- **Location**:
  - Asked first: on the first start the app asks *Show the weather where you are?* before it talks to GeoClue. The answer is remembered and can be changed in *Settings → Privacy*. With *No* the app forgets the last GeoClue position and shows the weather for a place you pick. (People upgrading from 0.1.11 or older are not asked again.)
  - GeoClue2 over D-Bus, with the accuracy radius, the source (Wi-Fi, IP address, GPS) and a quality label.
  - A warning when the accuracy is worse than 5 km.
  - Clear messages when GeoClue is missing, access was denied, or Location Services are off.
- **Places**:
  - Search by name (Open-Meteo geocoding, in Polish or English).
  - Exact coordinates (`50,0614 19,9366`, `50.0614, 19.9366`, `50.06N 19.94E`).
  - Saved places.
  - The forecast is always requested for coordinates. A name is only shown on screen.
- **Forecast** from Open-Meteo (`best_match`):
  - Current conditions: temperature, feels like, precipitation and its chance, wind and gusts, cloud cover, visibility, humidity, pressure, dew point, UV, sunrise and sunset.
  - Precipitation for the next 4 hours in 15-minute steps.
  - 48 hours, hour by hour.
  - 14 days. Days 8–14 are marked as lower confidence.
- **Rain | Snow switch**, one choice for the whole app (the Precipitation tile, the 48-hour chart and table, 14 days and the map's precipitation layer):
  - *Snow* shows centimetres of fresh snow: the next 24 hours with the time it falls most, snow on the ground, the next snowy day, and cm per hour and per day.
  - The switch starts on *Snow* when at least 0.1 cm is forecast for the next 24 hours; a choice by hand holds for that place until the next day.
  - A small dot marks the other side when it also has something (sleet). The radar stays rain only.
- **Moon** (a tile on the Now page):
  - Phase name, illuminated part in %, days to the next full or new moon.
  - Today's arc in the sky with moonrise and moonset and the Moon where it is now. After it has set, the arc keeps today's times with the Moon at its setting end and says when it rises next; a time on another day is marked *tomorrow* or *yesterday*.
  - Phases for today and the next 7 days.
  - Click the tile for the big view: a large Moon, moonrise and moonset, age, distance from Earth, the next four phases with dates and the phases for 14 days.
  - Everything is computed on your computer (Meeus' algorithms), no request leaves it. The Moon pictures are rendered from NASA's Lunar Reconnaissance Orbiter maps and mirrored in the southern hemisphere.
- **Honest data**:
  - Very light precipitation: Open-Meteo rounds amounts to 0.1 mm, so it can report *light rain* with 0.0 mm. The app then shows *< 0.1 mm*, *Very light precipitation (< 0.1 mm) in the next 4 hours*, and the map draws a faint glow where the model expects it.
  - The footer shows the provider, licence, model, fetch time and the distance to the model's grid point.
  - Missing values show "—".
  - Nothing is made up.
- **Automatic**:
  - Shows the cached forecast at once.
  - Refreshes every 30 minutes, and fetches again when you move more than 1 km.
  - Works offline with the last data.
  - Retries with a back-off and respects `Retry-After`.
- **Aurora** light/dark theme:
  - Follows the system or can be forced.
  - Own title bar and a backdrop that matches the weather.
- **Languages**: Polish (default) and English, switched in Settings.
- **Optional place names** from OpenStreetMap (Nominatim), **off by default**. When you turn them on, coordinates rounded to about 100 m are sent, and only when your location changes.

- **Town name without sending your location**: the nearest town comes from an offline GeoNames list shipped with the app. With a rough fix the app shows, for example, *Zakopane (nearby)* and offers *That's my place: Zakopane*. A saved place is then used automatically whenever the system's fix is rough and the place lies inside its uncertainty circle, while a precise fix (when you travel) still wins.
- **Charts** (0.0.3):
  - a meteogram for the next 24 hours (Now) and 48 hours: temperature with feels like, precipitation bars with chance and cloud cover, wind with the gust band;
  - hover over the chart to read the values for any hour;
  - a 24-hour trend in each tile;
  - a missing value leaves a gap and is never drawn as zero.
- **Day details** (click a day):
  - minimum and maximum temperature, feels like, chance and amount of precipitation, wind and gusts, cloud cover, sunrise and sunset, and the conditions;
  - the day's own hour-by-hour meteogram.
- **Living backdrop**: sun with rays, drifting clouds, rain, lightning flashes, snow with flakes of different sizes, fog and a night sky with moon, stars and aurora, plus animated weather icons.
  - All of it runs on one shared clock: 12 frames/s, or 24 for rain and snow.
  - It stops when the window is hidden or minimized, when animations are off in Settings, or when the system's *Reduce animation* is on.
- **Units**: °C or °F; km/h, m/s or mph.
- **Top bar icon**: the weather glyph with the current temperature as text next to it, drawn by GNOME Shell in the panel's own font (Ayatana AppIndicator 3, menu over com.canonical.dbusmenu). The menu shows the place and conditions and has *Show window*, *Refresh* and *Quit*. Without the Ayatana library a Qt fallback paints the temperature into the icon.
  - *Close to the top bar icon* is an option and is off by default.
  - Without a tray host the window never vanishes: the app asks whether to quit or keep the window.

- **Weather map** (*Map* tab, or click the feels-like, precipitation, wind or cloud tile):
  - precipitation, temperature, wind (moving particles) and clouds hour by hour for 24 h, with a time line, *Play* and a legend;
  - for precipitation the time line starts 2 hours back with real radar (RainViewer);
  - the base map works offline: Natural Earth coasts, lakes and borders plus GeoNames towns, drawn in the Aurora style, so no map server sees where you look;
  - the forecast comes from one Open-Meteo request for 81 points around you, kept for an hour.

- **Storms** tab: the map on the thunderstorm-risk layer with a 100 km circle and a summary (*A thunderstorm is possible: Sun about 16:00, about 40 km SW of you*). The risk comes from the forecast: lightning potential (ICON-D2), CAPE and forecast thunderstorms. On top of it, **real lightning** of the last 30 minutes seen by the EUMETSAT MTG Lightning Imager satellite: dots coloured by age (0–5, 5–10, 10–20, 20–30 min), the newest pulsing, and the nearest strike in the summary (*Lightning in the last 30 min: nearest about 12 km SW of you, at 21:25*). Lightning within 30 km gives a notification, a banner and a stormy backdrop.
- **Updates**:
  - Once a day the app asks GitHub whether a newer release exists (on by default, switch in *Settings → Updates*, or *Check now*). GitHub sees only your IP address; no location or settings are sent.
  - A new version gives one notification, a banner and an entry in the ☰ menu.
  - *Update* downloads the release's `.deb` from this repository only, checks its size, the SHA-256 digest GitHub publishes with it and the package name and version, then installs it with `pkexec apt-get install` (the system asks for your password, never the app). Then *Restart* switches to the new version.
  - A release without a digest is never installed by the app; you get its release page instead.
- **Severe weather notifications**: heavy rain (≥ 4 mm/h or ≥ 10 mm in 3 h), snowstorm (≥ 1.5 cm/h with gusts ≥ 45 km/h, or ≥ 3 cm/h) and thunderstorm in the next 12 hours.
  - One notification per event, plus a banner in the window.
  - Switch them off as a whole or per kind in Settings.
  - These are model-based hints, not official warnings.
- **Dock icon with the temperature**: while the app runs, the dock icon carries the current temperature in a badge, drawn for the light or dark system theme; the plain icon comes back when the app quits (option in Settings).
- The map shows the value of the layer at your place and next to each town.
- The top bar menu has fold-out 3-day and 7-day forecasts, and a *Desktop widget* check item that switches the widget on or off.
- **Desktop widget** (GNOME Shell extension, see below): a small, medium or large weather card on the desktop.

## Desktop widget

The package also installs a GNOME Shell extension, **Weather Near You widget** (`weather-near-you-widget@jgu`, GNOME Shell 51). It puts a weather card on the wallpaper, under the windows, in the Aurora light or dark look of the system:

- **Small**: place, temperature, sky, today's high and low.
- **Medium**: now (feels like, wind, precipitation) and 5 days.
- **Large**: now, a 24-hour chart (temperature line, rain or snow bars) and 7 days with their low–high range.
- Drag the card anywhere (it remembers the spot and its monitor). Click it to open the app. Right-click for the size, the app and the widget settings (size, background opacity, put it back).
- The widget never goes online and never sees your location. After each update the app writes what the card shows (place name, weather, no coordinates) to `~/.cache/linux-weather-near-you/widget.json`; the widget only reads that file. While the app is closed it keeps the last data, moves *now* along the forecast hours and shows the age of the data after 2 hours.

To switch it on: install the package, log out and in again (on Wayland GNOME Shell only loads new extensions at login), then enable *Weather Near You widget* in the Extensions app. Later you can switch it off and on again from the app's top bar menu (*Desktop widget*); the item appears once the extension is installed. With the *Desktop Icons NG* extension on, its desktop window covers the card.

Keyboard: `Ctrl+R` refresh, `Ctrl+L` choose place, `Ctrl+1…5` views, `F11` full screen, `Ctrl+Q` quit.

## Data sources

| What | Source | Licence / terms |
|---|---|---|
| Forecast | [Open-Meteo](https://open-meteo.com/) | CC BY 4.0; free API for non-commercial use |
| Place search | Open-Meteo geocoding, [GeoNames](https://www.geonames.org/) data | CC BY 4.0 |
| Place names (optional) | [Nominatim](https://nominatim.org/) / © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors | ODbL, usage policy (max 1 request/s) |
| Your location | GeoClue (system service) | — |
| Town names (offline) | [GeoNames](https://www.geonames.org/) cities1000, shipped | CC BY 4.0 |
| Base map (offline) | [Natural Earth](https://www.naturalearthdata.com/) 10m, shipped | public domain |
| Lightning (last 30 min) | [EUMETSAT](https://www.eumetsat.int/) MTG Lightning Imager, Accumulated Flash Area via the public [EUMETView](https://view.eumetsat.int/) WMS (no account) | © EUMETSAT; one picture every 5 min for a box of about 8° × 5° around you, centre rounded to 0.25° |
| Radar (map, last 2 h) | [RainViewer](https://www.rainviewer.com/) | free for personal / small-scale use; *Weather data by RainViewer* |
| Moon pictures (shipped) | NASA's [CGI Moon Kit](https://svs.gsfc.nasa.gov/4720) (LRO LROC colour mosaic and LOLA elevation), NASA Goddard Scientific Visualization Studio; rendered by `tools/gen_moon.py` | public domain (NASA) |
| Updates | [GitHub Releases API](https://docs.github.com/en/rest/releases/releases) of this repository | once a day, no data besides the request itself |
| Font | [Outfit](https://github.com/Outfitio/Outfit-Fonts) | SIL OFL 1.1 |

## Install

Download `linux-weather-near-you_1.0.2_all.deb` from the [Releases](https://github.com/jgu-linux-apps/linux-weather-near-you/releases) page, then:

```bash
sudo apt install ./linux-weather-near-you_1.0.2_all.deb
```

All dependencies (PySide6, Qt Quick modules) come from the Ubuntu archive.

## Development

```bash
cd src
dbus-run-session -- python3 -m unittest discover -s tests   # Qt tests need PySide6, run them on a private bus
./linux-weather-near-you --debug          # run from the source tree
bash tools/build_deb.sh                   # build dist/linux-weather-near-you_<version>_all.deb
tools/widget-nested/run.sh /tmp/wny-test  # desktop widget in a headless, isolated GNOME Shell (needs 4 GB free)
```

## Version history

### 1.0.2 (2026-12-24): fog that looks like fog

- The fog backdrop (window and the big card on the Now page) is now three soft, uneven banks drifting at different speeds over a haze that thickens towards the ground. Before, it was a row of bands with visible rounded ends.
- The big fog icon has soft wisps centred under the cloud instead of solid bars. With animations off, fog looks the same, only still.
- The light fog sky is a little greyer, so the fog shows on it.

### 1.0.1 (2026-12-22): tray icon on a light top bar

- The tray weather icon reads on a light top bar too (e.g. the Aurora theme in light mode): clouds get a darker
  outline, fog lines and rain or snow drops are darker and the Moon is outlined. The icons are made from the
  app's glyphs by `tools/make_tray_icons.py` (`icons/weather-tray/`); the app window and the desktop widget are unchanged.

### 1.0.0 (2026-12-13): a weather widget on the desktop

- New GNOME Shell extension *Weather Near You widget* in the same package: a small, medium or large Aurora card on the desktop, under the windows (see *Desktop widget*). Built over four test builds (0.1.22 snapshot for the widget, 0.1.23 medium card, 0.1.24 all sizes, menu and settings, 0.1.25 on/off in the top bar menu).
- The top bar menu has *Desktop widget*: untick it to switch the widget off, tick it to bring it back (through GNOME Shell, like the Extensions app; the choice stays after a new login).
- The app writes `~/.cache/linux-weather-near-you/widget.json` after each update, only when something changed, with no coordinates.

### 0.1.21 (2026-12-12): the Moon after moonset

- Moon tile and big view: once the Moon has set, *In the sky today* keeps today's moonrise and moonset with the Moon dimmed at the setting end and the note *has set · rises tomorrow …*. Before, it switched to the next day's times without saying so and parked the Moon at the rise, so it looked as if it had stopped and would set later that evening.
- Moonrise and moonset times that fall on another day carry *tomorrow* or *yesterday*.

### 0.1.20 (2026-12-12): rain or snow

Release with the 0.1.15–0.1.19 test builds:

- Rain | Snow switch across the app (see Features). Open-Meteo now also gives the daily fresh-snow sum and snow depth, in the same request; the map's grid asks for snowfall in its one request too.
- 48-hour chart: *Now*, *Tomorrow* and the next day's name share their own row above the hours; the now line and day lines no longer cross the panel captions or the value labels; the first precipitation bar, the baseline and the cloud strip start at the now line.
- The map icon of the Wind tile sits in the same corner as on the other tiles.
- Fixed: the daily mean cloud cover in 14 days always showed "—" (it was requested but never read).

### 0.1.14 (2026-12-12): calm skies

- Night after sunset: day or night now follows the current time against today's sunrise and sunset, not the moment of the last fetch, so afternoon data no longer keeps the sun and its rays up in the evening.
- Rain, snow and lightning over the whole window play for a few seconds, clearly visible (start, new forecast, change of weather, showing the window again) and then fade out. Only the main weather card keeps rain or snow falling, and only while it actually rains or snows.
- Smaller, subtler raindrops and snowflakes; far fewer and dimmer stars at night, so the text stays readable.

### 0.1.12 (2026-12-06): location only with your yes

- First start: an Aurora question before GeoClue is used (*Use my location* / *I'll pick a place*), remembered, with a switch in *Settings → Privacy*. Existing settings count as an earlier yes.
- *No*: GeoClue stops and the last position is forgotten; saved places keep working. *My location* asks again.

### 0.1.11 (2026-12-06): the Moon, updates, very light rain

Release with everything from the 0.1.4–0.1.10 test builds below, plus:

- The condition keeps its plain name (*Light rain*) when the amount is below 0.1 mm; the 4-hour nowcast says *Very light precipitation (< 0.1 mm)*.

### 0.1.10 (2026-12-06): very light precipitation (test build)

- When the model's weather code says rain, drizzle or snow but the amount is below 0.1 mm, the condition, the precipitation tile, the 4-hour nowcast and the map now agree: *< 0.1 mm* and a faint glow on the precipitation map (the map also reads the grid's weather codes; the 15-minute nowcast now asks for weather codes too).

### 0.1.9 (2026-12-06): rain falls from the cloud (test build)

- The animated weather icon draws the cloud, the drops, the flakes and the fog lines in one square, so the rain and snow fall from under the cloud even where the layout gives the icon less room (the big icon on the Now page).
- Snowflakes sway a little as they fall; the floating clouds move again.

### 0.1.8 (2026-12-06): updates from GitHub (test build)

- Daily check for a new release (on by default, switch and *Check now* in Settings), one notification per version, a banner and a ☰ menu entry.
- *Update* downloads the `.deb`, verifies size, SHA-256 digest and package fields, installs it through `pkexec apt-get install` and offers a restart.

### 0.1.7 (2026-12-06): brighter Moon shadow, wheel over the arrows (test build)

- The Moon's shadowed part is brighter, so the whole Moon stays visible near the new moon.
- The mouse wheel also turns the tile pages over the ▲ ● ▼ column, and over every tile; wheels and touchpads that send only pixel steps work too.

### 0.1.6 (2026-12-06): tiles react everywhere (test build)

- A tile that opens something (the map, the Moon's big view) now reacts to a click anywhere on it. Before, only its chart area at the bottom did, so clicking the Moon on its arc did nothing.
- The mouse wheel turns the tile pages one notch at a time; small touchpad movements add up to one page instead of flying through all of them.

### 0.1.5 (2026-12-06): the Moon, big (test build)

- Click the Moon tile for a big view: large Moon, phase and illumination, moonrise and moonset, the Moon's age and distance from Earth, today's arc across the whole width, the next four principal phases with date and time, and the phases for 14 days.
- The whole Moon is always visible now: the shadowed part shows the dimmed surface, so a thin crescent or a new moon no longer looks like a black disk.
- Sharper Moon pictures (256 px), still smaller on disk (palette PNG).

### 0.1.4 (2026-12-06): the Moon (test build)

- New Moon tile on the Now page (last page of the tiles, full width): phase, illumination, next full or new moon, moonrise and moonset with the Moon on its arc, and the phases for the next 7 days.
- Phases from Meeus' Astronomical Algorithms (within a minute), rise and set from a low-precision lunar position (within a few minutes). Computed locally.
- Realistic Moon pictures, pre-rendered from NASA's public-domain LRO maps with the Sun's light for each of 30 phase steps.

### 0.1.3 (2026-12-06): one window from the dock

- The app runs once per session. Clicking its dock or menu icon while it already runs (also when it is hidden in the tray) now brings the existing window to the front; before, every click started another copy with another tray icon.

### 0.1.2 (2026-12-06): first public release

- The mouse wheel (or two fingers on a touchpad) zooms the *Map* and *Storms* maps: one step per notch, with a short pause so a fast wheel does not jump over a step.
- *14 days*: the detail tiles (feels like, precipitation, wind, clouds, sun, UV) are taller and their values larger; before, the line under the value (chance of rain, gusts) touched or crossed the tile's bottom edge.

### 0.1.1 (2026-12-05): menu and first start (test build)

- Everything from the 0.0.x test builds (see below), now published with a release .deb.
- The ☰ menu: rows no longer seem to overlap. The glow at the top of the menu looked like a highlighted first row next to the real hover highlight; it is now a thin aurora line, and highlights keep a small gap between rows.
- On first start the app asks the system (GeoClue) for your own location; there is no built-in default place. Until a fix arrives it offers to choose the place by hand.

### 0.1.0 (2026-12-05): Aurora menu (test build)

- The ☰ menu in the Aurora style: a rounded sheet with an aurora glow, line icons, a gradient highlight, a switch for *Full screen* and a red *Quit*. It opens leftwards from the button and is as wide as its longest item; before, it was the plain Qt menu, *Full screen* was indented and *Locate again* was cut off.

### 0.0.9 (2026-12-05): real lightning, Aurora settings, temperature on the dock icon (test build)

- Real lightning from the EUMETSAT MTG Lightning Imager satellite (public EUMETView service, no account needed): the last 30 minutes on the *Storms* map, the nearest strike in the summary, and a notification, banner and stormy backdrop when lightning is within 30 km. It can be switched off in Settings.
- The dock icon shows the current temperature in a badge, readable with the light and the dark system theme.
- Settings and About redone in the Aurora style: centred glass sheet with an aurora header, sections as cards, gradient switches. About now names the app *Linux Weather Near You* and lists all data sources.
- When the window was not maximized, the backdrop's clouds and glows stopped 12 px short of the top and bottom edges, which showed as a darker band under the title bar and above the footer. The backdrop now fills the window and is cut to the rounded corners.
- The map no longer shows "−0°" for values just below zero; they are rounded first (−0.3 → 0°, −0.6 → −1°).

### 0.0.8 (2026-12-05): smooth map playback (test build)

- Map playback no longer blinks. The forecast is interpolated in time (6 steps an hour) and shown as one picture that is replaced only when the next one is ready; radar frames also keep the old picture until the new one has loaded. Before, two half-transparent layers were cross-faded, which dimmed the map once per hour, and a new hour's image was briefly blank.
- The map's forecast grid (81 points, which Open-Meteo counts as 81 calls) is also kept on disk for an hour, so restarting the app does not fetch it again. Tests never use the network.

### 0.0.7 (2026-12-05): storms, notifications, forecast in the top bar (test build)

- *Storms* tab (thunderstorm risk within 100 km, from the forecast) and a storm layer on the map.
- Notifications about heavy rain, snowstorms and thunderstorms in the next 12 hours, with switches in Settings; the current warning also shows as a banner.
- Map: the value at your place and next to towns.
- Top bar menu: fold-out 3-day and 7-day forecasts.

### 0.0.6 (2026-12-05): weather map, window to the front (test build)

- Weather map with 24-hour playback (precipitation, temperature, wind particles, clouds) and the last 2 hours of radar; the tiles open it on their layer.
- *Show window* brings the window in front of other windows: the panel's XDG activation token is taken from the ProvideXdgActivationToken call (libayatana-appindicator3 does not implement it) and handed to Qt.
- The dock/menu icon follows light/dark, also while the app is closed (small helper started at login and by the app).
- Today card: the sky reaches the card edges (it was cut 19 px below the top); clouds keep away from the rounded corners.

### 0.0.5 (2026-12-05): working top bar menu, smooth clouds (test build)

- Top bar: now uses Ayatana AppIndicator 3 (GTK menu over com.canonical.dbusmenu). The GLib-only Ayatana library used in 0.0.4 exports its menu as org.gtk.Menus, which the Ubuntu AppIndicator extension does not understand, so 0.0.4 showed an icon without a menu.
- Backdrop: clouds, glows and sun rays are SVG images rasterised once. Vector radial gradients came out as hard blocks on NVIDIA/OpenGL. Clouds now drift in two layers (parallax) at a pace you can actually see.
- GeoClue time-outs are recognised by their error code, also when the system message is translated (it arrived in Polish).

### 0.0.4 (2026-12-05): readable top bar, bigger today card (test build)

- Top bar: the temperature is a text label next to the weather icon (Ayatana AppIndicator), readable like the clock. *Quit* from the menu works; the old Qt menu was re-created on every settings change and the panel kept a copy whose actions were gone.
- Location: a compact pin with the place name in the title bar; click it for the details (coordinates, accuracy, source) and actions.
- GeoClue trouble (here the system service once failed to start within 90 s) no longer shows a big error when a location is in use: it becomes a note in the location card, and the app asks GeoClue again after 30 s, 2, 5 and 15 min.
- Today card about twice as wide, with its own living sky behind the text. The tiles sit two per row; ▲ ▼ (or the mouse wheel) page through them.

### 0.0.3 (2026-12-05): charts, living backdrop, top bar icon (test build)

- Meteogram for 24 h, 48 h and each day; 24-hour trends in the tiles; day details with cloud cover and feels like.
- Animated backdrop and icons on a capped shared clock, with an *Animations* switch.
- Town name from an offline GeoNames list; *That's my place*; saved places used automatically when the fix is rough.
- Units °C/°F and km/h, m/s, mph.
- Top bar icon with the current temperature; optional close to the icon.
- Outfit font bundled (SIL OFL 1.1). In Polish the app is named *Pogoda Blisko Ciebie*.
- Hourly forecast now covers all 14 days. The cache format changed, so older cached data is fetched again.

### 0.0.2 (2026-12-05): foundation (test build)

- Project structure (Python + PySide6 + Qt Quick), GeoClue location, Open-Meteo forecast, cache, settings, Polish/English texts, unit tests, `.deb` packaging.

### 0.0.1 (2026-12-05): Aurora mockup

- Visual design for light and dark, the three views, the title bar, the app icon and the weather backdrops (`design/`).

## Roadmap

- A second forecast source (MET Norway), once its terms are accepted.
- Autostart and start minimized.
