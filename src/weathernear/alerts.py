"""Warnings for the coming hours from the forecast in use: heavy rain, snowstorm, thunderstorm.

Thresholds (model values, per hour, for the forecast point):
  heavy rain   precipitation ≥ 4 mm/h, or ≥ 10 mm within 3 hours (and it is not snow)
  snowstorm    snowfall ≥ 1.5 cm/h with gusts ≥ 45 km/h, or snowfall ≥ 3 cm/h
  thunderstorm WMO weather code 95, 96 or 99

Each event is announced once (key: kind + first hour); notified keys are kept for two days.
These are forecast-based hints, not official warnings of a weather service.
"""
import time

from . import strings
from .present import hm, num, tzinfo_for

HORIZON_H = 12
RAIN_MMH, RAIN_3H = 4.0, 10.0
SNOW_CMH, SNOW_HEAVY_CMH, SNOW_GUSTS = 1.5, 3.0, 45.0
STORM_CODES = {95, 96, 99}
KINDS = ("rain", "snow", "storm")


def find(fc, now=None, horizon_h=HORIZON_H):
    """Events in the next hours: [{kind, start (unix), peak value, ...}], at most one per kind."""
    if fc is None:
        return []
    now = now or time.time()
    hours = [h for h in fc.hourly if now - 1800 <= h.time <= now + horizon_h * 3600]
    out = {}

    def add(kind, h, **info):
        if kind not in out:
            out[kind] = {"kind": kind, "start": h.time, **info}
        else:                                   # keep the strongest value of the event
            for k, v in info.items():
                if isinstance(v, (int, float)) and v > out[kind].get(k, 0):
                    out[kind][k] = v

    for i, h in enumerate(hours):
        p = h.precipitation or 0.0
        snow = h.snowfall or 0.0
        gust = h.wind_gusts or 0.0
        if h.weather_code in STORM_CODES:
            add("storm", h, gusts=gust)
        if snow >= SNOW_HEAVY_CMH or (snow >= SNOW_CMH and gust >= SNOW_GUSTS):
            add("snow", h, snow=snow, gusts=gust)
        three = sum((x.precipitation or 0.0) for x in hours[i:i + 3])
        three_snow = sum((x.snowfall or 0.0) for x in hours[i:i + 3])
        if snow < 0.2 and three_snow < 0.5 and (p >= RAIN_MMH or three >= RAIN_3H):
            add("rain", h, mmh=p, mm3=three)
    return sorted(out.values(), key=lambda e: e["start"])


def key(event):
    return f'{event["kind"]}@{int(event["start"]) // 3600}'


def text(event, fc, place, lang="pl"):
    """(title, body) for a notification."""
    T = lambda k, **kw: strings.t(lang, k, **kw)  # noqa: E731
    at = hm(event["start"], tzinfo_for(fc))
    n = lambda v, d=0: num(v, d, lang)  # noqa: E731
    kind = event["kind"]
    if kind == "rain":
        detail = T("alert.rain.body", time=at, mmh=n(event.get("mmh"), 1), mm3=n(event.get("mm3"), 0))
    elif kind == "snow":
        detail = T("alert.snow.body", time=at, cm=n(event.get("snow"), 1), gusts=n(event.get("gusts")))
    else:
        detail = T("alert.storm.body", time=at, gusts=n(event.get("gusts")))
    return T(f"alert.{kind}.title", place=place), detail + " " + T("alert.note")


def to_notify(fc, enabled, notified, now=None):
    """Events to announce now: enabled kinds, not announced before. `notified` is {key: unix}."""
    now = now or time.time()
    return [e for e in find(fc, now) if enabled.get(e["kind"], True) and key(e) not in notified]


def prune(notified, now=None):
    now = now or time.time()
    return {k: t for k, t in notified.items() if now - t < 2 * 86400}
