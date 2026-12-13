"""Snapshot for the desktop widget (GNOME Shell extension weather-near-you-widget@jgu).

The app is the only one that talks to Open-Meteo and knows the location. After each rebuild it
writes ~/.cache/linux-weather-near-you/widget.json with what the widget card shows: the place
name, the current weather, 48 hours and 8 days, already in the user's units and language, plus
the few UI strings the widget needs. No coordinates. The widget only reads this file, so it
keeps showing the last data (with their age) while the app is closed or offline.

Times are epoch seconds; hour labels are in the forecast's time zone. The widget itself drops
hours that have passed, so a file that is a few hours old still shows "now" correctly.
"""
import json
import logging
import os

from . import present, strings
from .paths import cache_dir, data_root, write_atomic
from .version import VERSION

log = logging.getLogger(__name__)

FORMAT = 1
FILE_NAME = "widget.json"
HOURS = 48
DAYS = 8
STRING_KEYS = ("wid.today", "wid.now", "wid.feels", "wid.updated", "wid.stale", "wid.open", "wid.size",
               "wid.small", "wid.medium", "wid.large", "wid.settings", "wid.nodata", "wid.min", "wid.h", "wid.d")


def path():
    return os.path.join(cache_dir(), FILE_NAME)


def _raw(v, digits=1):
    return None if v is None else round(float(v), digits)


def build(view, place, lang="pl"):
    """The snapshot dict from the presented view (present.present_forecast), or None without data."""
    if not view or not view.get("current") or not view.get("hours"):
        return None
    cur, units = view["current"], view.get("units", {})
    hours = view["hours"][:HOURS]
    days = view.get("days", [])[:DAYS]
    first = hours[0]
    return {
        "format": FORMAT,
        "app": VERSION,
        "lang": lang,
        "place": place or "",
        "fetched": view.get("meta", {}).get("fetchedAt"),
        "provider": view.get("meta", {}).get("provider", ""),
        "iconDir": os.path.join(data_root(), "icons", "weather"),
        "units": {"temp": units.get("temp", "°C"), "wind": units.get("wind", "km/h"), "precip": "mm", "snow": "cm"},
        "current": {
            "time": first.get("time"),
            "temp": cur.get("tempRaw"),
            "feels": _raw(cur.get("feelsRaw")),
            "condition": cur.get("condition", ""),
            "icon": cur.get("icon", ""),
            "isDay": bool(cur.get("isDay", True)),
            "wind": cur.get("wind", present.DASH),
            "windDeg": cur.get("windDeg", 0),
            "windDir": cur.get("windDir", ""),
            "precip": cur.get("precip", present.DASH),
            "hi": _raw(days[0].get("hiRaw")) if days else None,
            "lo": _raw(days[0].get("loRaw")) if days else None,
        },
        "hours": [{
            "time": h["time"], "label": h["label"] if i else h["hour"][:2],
            "temp": _raw(h.get("tempRaw")), "precip": _raw(h.get("precipRaw")), "snow": _raw(h.get("snowRaw")),
            "icon": h.get("icon", ""), "isDay": bool(h.get("isDay", True)), "condition": h.get("condition", ""),
            "wind": h.get("wind", present.DASH),
        } for i, h in enumerate(hours)],
        "days": [{
            "date": d.get("dateIso", ""), "dayShort": d.get("dayShort", ""),
            "icon": d.get("icon", ""), "hi": _raw(d.get("hiRaw")), "lo": _raw(d.get("loRaw")),
            "precip": _raw(d.get("precipRaw")), "snow": _raw(d.get("snowRaw")),
        } for d in days],
        "strings": {k[4:]: strings.t(lang, k) for k in STRING_KEYS},
    }



class Writer:
    """Writes the snapshot only when it changed (rebuilds happen often, the widget watches the file)."""

    def __init__(self, file_path=None):
        self.file_path = file_path or path()
        self._last = None

    def update(self, view, place, lang="pl"):
        snap = build(view, place, lang)
        if snap is None:
            return False
        text = json.dumps(snap, ensure_ascii=False, separators=(",", ":"))
        if text == self._last:
            return False
        try:
            write_atomic(self.file_path, text)
        except OSError as e:
            log.warning("widget snapshot write failed: %s", e)
            return False
        self._last = text
        return True
