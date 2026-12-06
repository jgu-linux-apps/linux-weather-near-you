"""Settings in ~/.config/linux-weather-near-you/settings.json.

A damaged file is kept as settings.json.bad and the defaults are used, so the app always starts.
"""
import copy
import json
import logging
import os

from .paths import config_dir, write_atomic

log = logging.getLogger(__name__)

DEFAULTS = {
    "language": "pl",              # "pl" | "en"
    "theme": "system",             # "system" | "light" | "dark"
    "location_mode": "auto",       # "auto" = GeoClue, "place" = a saved/manual place
    "location_consent": None,      # GeoClue allowed in the app: None = not asked yet, True, False
    "active_place": None,          # index into places when location_mode == "place"
    "places": [],                  # [{"name", "lat", "lon", "detail"}]
    "last_location": None,         # last GeoClue fix: {"lat","lon","accuracy","timestamp","description"}
    "reverse_geocoding": False,    # Nominatim: off until the user turns it on
    "reverse_name": None,          # {"lat","lon","name"} cached result for the last fix
    "window": {"width": 1240, "height": 800, "maximized": False},
    "temp_unit": "c",              # "c" | "f"
    "wind_unit": "kmh",            # "kmh" | "ms" | "mph"
    "animations": True,            # animated backdrop and icons
    "tray": True,                  # icon with the current weather in the top bar
    "close_to_tray": False,        # the window's X hides to the tray instead of quitting (opt-in)
    "alerts": True,                # notifications about heavy rain / snowstorm / thunderstorm
    "alert_rain": True,
    "alert_snow": True,
    "alert_storm": True,
    "lightning": True,             # real lightning from EUMETSAT (MTG Lightning Imager), every 5 min
    "dock_temp": True,             # current temperature drawn on the dock icon
    "notified": {},                # announced events {key: unix time}, kept two days
    "update_check": True,          # ask GitHub for a new release once a day
    "update_last_check": 0,        # unix time of the last check
    "update_notified": "",         # version already announced by a notification
}


class Settings:
    def __init__(self, path=None):
        self.path = path or os.path.join(config_dir(), "settings.json")
        self.data = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                stored = json.load(f)
            if not isinstance(stored, dict):
                raise ValueError("settings root is not an object")
        except FileNotFoundError:
            return
        except (OSError, ValueError) as e:
            log.warning("settings unreadable (%s), using defaults", e)
            try:
                os.replace(self.path, self.path + ".bad")
            except OSError:
                pass
            return
        for key, value in stored.items():
            if key in DEFAULTS:
                self.data[key] = value
        if "location_consent" not in stored:
            # settings from before 0.1.12: this person already uses the app with GeoClue; don't ask
            self.data["location_consent"] = True
        self._sanitize()

    def _sanitize(self):
        d = self.data
        if d["language"] not in ("pl", "en"):
            d["language"] = "pl"
        if d["theme"] not in ("system", "light", "dark"):
            d["theme"] = "system"
        if d["location_mode"] not in ("auto", "place"):
            d["location_mode"] = "auto"
        if d["location_consent"] not in (None, True, False):
            d["location_consent"] = None
        places = []
        for p in d["places"] if isinstance(d["places"], list) else []:
            try:
                lat, lon = float(p["lat"]), float(p["lon"])
                if -90 <= lat <= 90 and -180 <= lon <= 180:
                    places.append({"name": str(p.get("name") or ""), "lat": lat, "lon": lon,
                                   "detail": str(p.get("detail") or "")})
            except (KeyError, TypeError, ValueError):
                continue
        d["places"] = places
        ap = d["active_place"]
        if not isinstance(ap, int) or not 0 <= ap < len(places):
            d["active_place"] = None
            if d["location_mode"] == "place":
                d["location_mode"] = "auto"
        if d["temp_unit"] not in ("c", "f"):
            d["temp_unit"] = "c"
        if d["wind_unit"] not in ("kmh", "ms", "mph"):
            d["wind_unit"] = "kmh"
        d["animations"] = bool(d["animations"])
        d["tray"] = bool(d["tray"])
        d["close_to_tray"] = bool(d["close_to_tray"])
        for k in ("alerts", "alert_rain", "alert_snow", "alert_storm"):
            d[k] = bool(d[k])
        d["update_check"] = bool(d["update_check"])
        if not isinstance(d["update_last_check"], (int, float)):
            d["update_last_check"] = 0
        if not isinstance(d["update_notified"], str):
            d["update_notified"] = ""
        if not isinstance(d["notified"], dict):
            d["notified"] = {}
        if not isinstance(d["window"], dict):
            d["window"] = copy.deepcopy(DEFAULTS["window"])

    def get(self, key):
        return self.data[key]

    def set(self, key, value):
        self.data[key] = value
        self.save()

    def save(self):
        try:
            write_atomic(self.path, json.dumps(self.data, ensure_ascii=False, indent=1))
        except OSError as e:
            log.error("cannot save settings: %s", e)
