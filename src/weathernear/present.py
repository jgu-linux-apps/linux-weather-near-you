"""Forecast + Location → plain dicts of display-ready texts for QML.

All number and time formatting lives here (decimal comma and "−" in Polish, the point's own
time zone), so QML only lays things out and this logic is unit-tested. Missing values become
"—": nothing is invented.
"""
import time
from datetime import datetime, timedelta, timezone

from . import moon, strings
from .geo import distance_km, fmt_coords
from .location.model import LOW_ACCURACY, quality
from .weathercodes import TRACE_BELOW, describe, is_precip, is_trace

DASH = "—"
STALE_AFTER = 2 * 3600          # data older than this is flagged in the UI
SNOW_MIN = 0.1                 # cm: less fresh snow than this does not count as "snow expected"
WET_QUARTER = 0.05             # mm in 15 min: below that it is not worth announcing
COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
TEMP_UNITS = {"c": "°C", "f": "°F"}
WIND_UNITS = {"kmh": "km/h", "ms": "m/s", "mph": "mph"}


class Units:
    """Display units. Data stays metric (°C, km/h) everywhere else: cache, providers, tests."""

    def __init__(self, temp="c", wind="kmh"):
        self.temp = temp if temp in TEMP_UNITS else "c"
        self.wind = wind if wind in WIND_UNITS else "kmh"

    def t(self, c):
        if c is None:
            return None
        return c * 9 / 5 + 32 if self.temp == "f" else c

    def t_delta(self, d):
        if d is None:
            return None
        return d * 9 / 5 if self.temp == "f" else d

    def w(self, kmh):
        if kmh is None:
            return None
        return kmh / 3.6 if self.wind == "ms" else kmh / 1.609344 if self.wind == "mph" else kmh

    @property
    def wind_digits(self):
        return 1 if self.wind == "ms" else 0

    def labels(self):
        return {"temp": TEMP_UNITS[self.temp], "wind": WIND_UNITS[self.wind], "tempKey": self.temp, "windKey": self.wind}


def num(v, digits=0, lang="pl", unit=""):
    if v is None:
        return DASH
    s = f"{v:.{digits}f}"
    if s.startswith("-") and float(s) == 0:
        s = s[1:]                    # no "−0"
    if lang == "pl":
        s = s.replace(".", ",")
    s = s.replace("-", "−")
    return f"{s}{unit}" if unit else s


def distance(meters, lang="pl"):
    if meters is None:
        return DASH
    if meters < 1000:
        return f"{int(round(meters, -1 if meters >= 100 else 0))} m"
    km = meters / 1000
    return num(km, 1 if km < 10 else 0, lang) + " km"


def compass(deg):
    if deg is None:
        return ""
    return COMPASS[int((deg % 360) / 45 + 0.5) % 8]


def tzinfo_for(fc):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(fc.timezone)
    except Exception:  # noqa: BLE001 - unknown zone name or no tzdata: fixed offset from the API
        return timezone(timedelta(seconds=fc.utc_offset))


def local(ts, tz):
    return datetime.fromtimestamp(ts, tz)


def hm(ts, tz):
    return DASH if ts is None else local(ts, tz).strftime("%H:%M")


def uv_level(uv):
    if uv is None:
        return ""
    return "low" if uv < 3 else "moderate" if uv < 6 else "high" if uv < 8 else "very_high" if uv < 11 else "extreme"


def how_located(description):
    """GeoClue's free-text description (English, technical) → a key of loc.how.*"""
    d = (description or "").lower()
    if "ipf" in d or "fallback" in d or d.startswith("ip"):
        return "ip"
    if "wifi" in d or "wi-fi" in d:
        return "wifi"
    if "gps" in d or "nmea" in d:
        return "gps"
    if "3g" in d or "cdma" in d or "modem" in d or "cell" in d:
        return "cell"
    if "static" in d:
        return "static"
    return "unknown"


def present_location(loc, lang="pl", error=None, locating=False):
    """The location pill and banners.

    Sources: "geoclue" (fresh fix), "last" (last fix from a previous run), "place" (picked by hand),
    "auto-place" (a saved place chosen automatically because the fix is rough and the place lies
    inside its uncertainty circle)."""
    T = lambda k, **kw: strings.t(lang, k, **kw)  # noqa: E731
    if loc is None:
        return {"known": False, "title": T("loc.locating") if locating else T("loc.err.none"), "subtitle": "",
                "quality": "", "low": False, "error": T(f"loc.err.{error}") if error else "", "errorKind": error or "",
                "source": "", "accuracy": DASH, "nearby": "", "autoPlace": False, "isLast": False}
    q = quality(loc.accuracy)
    acc = distance(loc.accuracy, lang) if loc.accuracy is not None else ""
    fix_acc = distance(loc.fix_accuracy, lang) if loc.fix_accuracy is not None else ""
    how = T("loc.how." + how_located(loc.description))
    if loc.source == "place":
        title = loc.name or T("loc.place")
        src = T("loc.src.place")
    elif loc.source == "auto-place":
        title = loc.name or T("loc.place")
        src = T("loc.src.auto", dist=fix_acc or DASH)
    else:
        if loc.name:
            title = loc.name
        elif loc.nearby:
            title = T("loc.near", name=loc.nearby) if q in ("approx", "poor") else loc.nearby
        else:
            title = T("loc.last") if loc.source == "last" else T("loc.yours")
        src = T("loc.src.geoclue") + " · " + how
    parts = [fmt_coords(loc.lat, loc.lon, lang)]
    if loc.source == "auto-place":
        parts.append(T("loc.src.auto", dist=fix_acc or DASH))
    else:
        if acc:
            parts.append(T("loc.accuracy", dist=acc))
        parts.append(T(f"loc.q.{q}"))
    low = loc.source in ("geoclue", "last") and loc.accuracy is not None and loc.accuracy > LOW_ACCURACY
    return {
        "known": True, "title": title, "subtitle": " · ".join(parts), "quality": q, "source": src,
        "accuracy": acc or DASH, "coords": fmt_coords(loc.lat, loc.lon, lang),
        "low": low,
        "lowTitle": T("loc.low.title", dist=acc) if acc else "",
        "lowBody": T("loc.low.body", how=how, dist=acc or DASH),
        "nearby": loc.nearby if low else "",
        "confirmText": T("loc.confirm", name=loc.nearby) if low and loc.nearby else "",
        "autoPlace": loc.source == "auto-place",
        "error": T(f"loc.err.{error}") if error else "", "errorKind": error or "",
        # with a location in use a GeoClue problem is only a note in the location card
        "note": T("loc.err.soft", what=T(f"loc.err.{error}")) if error else "",
        "isLast": loc.source == "last",
        "name": title, "how": how if loc.source in ("geoclue", "last") else "",
    }


def is_day_now(now, today, current):
    """Day or night *now*: from today's sunrise/sunset, not from the provider's `is_day`, which
    belongs to the moment of the fetch. Cached data from the afternoon must not keep a sun in the
    sky after sunset. Without sunrise/sunset (polar day/night) the provider's flag decides."""
    if today is not None and today.sunrise and today.sunset and today.time <= now < today.time + 86400:
        return today.sunrise <= now < today.sunset
    if current is not None and current.is_day is not None:
        return bool(current.is_day)
    return True


def present_forecast(fc, loc=None, lang="pl", now=None, units=None):
    """Everything the three views and the footer show, or None without a forecast.
    Raw values (…Raw) are in display units and stay None when the provider gave none, so charts
    can leave a gap instead of drawing a made-up zero."""
    if fc is None:
        return None
    now = now or time.time()
    u = units or Units()
    T = lambda k, **kw: strings.t(lang, k, **kw)  # noqa: E731
    tz = tzinfo_for(fc)
    n = lambda v, d=0, unit="": num(v, d, lang, unit)  # noqa: E731
    tt = lambda c: n(u.t(c))  # noqa: E731
    ww = lambda k: n(u.w(k), u.wind_digits)  # noqa: E731
    days_short, days_long = strings.DAYS_SHORT[lang], strings.DAYS_LONG[lang]
    months, months_gen = strings.MONTHS[lang], strings.MONTHS_GEN[lang]

    # hours from the current one on (the cached list starts at fetch time)
    hour_start = now - (now % 3600)
    upcoming = [h for h in fc.hourly if h.time >= hour_start - 1800]
    hours = upcoming[:48]
    days = [d for d in fc.daily if d.time + 86400 > now][:14]
    today = days[0] if days else None

    c = fc.current
    cur_is_day = is_day_now(now, today, c)
    desc = describe(c.weather_code if c else None, cur_is_day)
    h0 = hours[0] if hours else None
    # the model's code says precipitation, its amount is below 0.1 mm: "< 0,1 mm", not "0,0"
    trace_now = bool(c and is_trace(c.weather_code, c.precipitation))
    condition = T("cond." + desc["condition"])

    def day_label(d, i):
        dt = local(d.time + 43200, tz)            # midday avoids DST edge cases
        if i == 0:
            return T("w.today")
        if i == 1:
            return T("w.tomorrow")
        return days_short[dt.weekday()]

    feels_note = T("w.feels.same")
    if c and c.apparent is not None and c.temperature is not None:
        diff = c.apparent - c.temperature
        feels_note = T("w.feels.colder") if diff <= -1 else T("w.feels.warmer") if diff >= 1 else T("w.feels.same")

    # nowcast from 15-minute precipitation
    q = [x for x in fc.quarters if x.time + 900 > now][:16]
    q_mm = [x.precipitation for x in q if x.precipitation is not None]
    nowcast_text = DASH
    if q_mm:
        total = sum(q_mm)
        wet = lambda x: (x.precipitation or 0) >= WET_QUARTER  # noqa: E731
        if not any(wet(x) for x in q):
            trace = trace_now or any(is_precip(x.weather_code) for x in q)
            nowcast_text = T("w.nowcast.trace") if trace else T("w.nowcast.dry")
        elif wet(q[0]):
            dry = next((i for i, x in enumerate(q) if not wet(x)), None)
            nowcast_text = T("w.nowcast.until", min=dry * 15) if dry else T("w.nowcast.rain", mm=n(total, 1))
        else:
            first = next(x for x in q if wet(x))
            nowcast_text = T("w.nowcast.starts", time=hm(first.time, tz))

    def day_long(d, i):
        return T("w.tomorrow").lower() if i == 1 else days_long[local(d.time + 43200, tz).weekday()]
    snow = present_snow(hours[:24], days, now, tz, n, T, day_long)

    cur = {
        **snow,
        "temp": tt(c.temperature) if c else DASH, "tempRaw": u.t(c.temperature) if c else None,
        "feels": tt(c.apparent) if c else DASH, "feelsRaw": u.t(c.apparent) if c else None, "feelsDiff": n(u.t_delta(c.apparent - c.temperature)) + "°"
        if c and c.apparent is not None and c.temperature is not None else "",
        "feelsNote": feels_note, "actual": T("w.actual", t=tt(c.temperature) + "°") if c else "",
        "condition": condition, "trace": trace_now, "icon": desc["icon"], "sky": desc["sky"], "isDay": cur_is_day,
        # rain/snow falls inside the hero card only while it actually rains or snows now
        "precipNow": bool(c and (is_precip(c.weather_code) or (c.precipitation or 0) >= TRACE_BELOW)),
        "hi": tt(today.temp_max) if today else DASH, "lo": tt(today.temp_min) if today else DASH,
        "sunrise": hm(today.sunrise, tz) if today else DASH, "sunset": hm(today.sunset, tz) if today else DASH,
        "humidity": n(c.humidity) if c else DASH, "dew": tt(c.dew_point) + "°" if c else DASH,
        "pressure": n(c.pressure) if c else DASH,
        "wind": ww(c.wind_speed) if c else DASH, "gusts": ww(c.wind_gusts) if c else DASH,
        "windDir": T("dir." + compass(c.wind_direction)) if c and c.wind_direction is not None else DASH,
        "windDeg": c.wind_direction if c and c.wind_direction is not None else 0,
        "clouds": n(c.cloud_cover) if c else DASH,
        "visibility": distance(c.visibility, lang) if c else DASH,
        "uv": n(c.uv_index, 1) if c else DASH, "uvLevel": T("w.uv." + uv_level(c.uv_index)) if c and c.uv_index is not None else "",
        "uvRaw": c.uv_index if c and c.uv_index is not None else 0,
        "uvMax": n(today.uv_max, 1) if today else DASH,
        "precip": ("< " + n(TRACE_BELOW, 1)) if trace_now else n(c.precipitation, 1) if c else DASH,
        "precipChance": n(h0.precipitation_probability) if h0 else DASH,
        "precipChanceRaw": h0.precipitation_probability if h0 and h0.precipitation_probability is not None else 0,
        "precipToday": n(today.precipitation_sum, 1, " mm") if today else DASH,
        "cloudsRaw": c.cloud_cover if c and c.cloud_cover is not None else 0,
        "time": hm(c.time, tz) if c else DASH,
        "dateLong": "",
        "nowcast": nowcast_text, "nowcastBars": [x.precipitation or 0 for x in q],
        "pressureRaw": c.pressure if c else None,
        # position of the sun on today's arc: 0 = sunrise, 1 = sunset, -1 = night / unknown
        "sunProgress": (max(0.0, min(1.0, (now - today.sunrise) / (today.sunset - today.sunrise)))
                        if today and today.sunrise and today.sunset and today.sunrise <= now <= today.sunset else -1),
    }
    ldt = local(now, tz)
    cur["dateLong"] = (f"{days_long[ldt.weekday()]}, {ldt.day} {months_gen[ldt.month - 1]}, {ldt:%H:%M}"
                       if lang == "pl" else f"{days_long[ldt.weekday()]}, {months_gen[ldt.month - 1]} {ldt.day}, {ldt:%H:%M}")

    def hour_row(h, i):
        d = describe(h.weather_code, h.is_day if h.is_day is not None else True)
        lt = local(h.time, tz)
        return {"label": T("w.now") if i == 0 else lt.strftime("%H"), "time": h.time,
                "hour": lt.strftime("%H:00"), "h": lt.hour, "dayStart": lt.hour == 0,
                "dayName": day_label_for_ts(h.time),
                "icon": d["icon"], "condition": T("cond." + d["condition"]),
                "temp": tt(h.temperature), "tempRaw": u.t(h.temperature),
                "feels": tt(h.apparent), "feelsRaw": u.t(h.apparent),
                "precip": n(h.precipitation, 1), "precipRaw": h.precipitation,
                "snow": n(h.snowfall, 1), "snowRaw": h.snowfall,
                "chance": n(h.precipitation_probability), "chanceRaw": h.precipitation_probability,
                "wind": ww(h.wind_speed), "windRaw": u.w(h.wind_speed),
                "gusts": ww(h.wind_gusts), "gustsRaw": u.w(h.wind_gusts),
                "windDeg": h.wind_direction or 0, "windDir": T("dir." + compass(h.wind_direction)) if h.wind_direction is not None else "",
                "clouds": n(h.cloud_cover), "cloudsRaw": h.cloud_cover,
                "humidity": n(h.humidity), "humidityRaw": h.humidity,
                "pressure": n(h.pressure), "uv": n(h.uv_index, 1), "uvRaw": h.uv_index,
                "isDay": bool(h.is_day) if h.is_day is not None else True}

    def day_label_for_ts(ts):
        dt = local(ts, tz)
        ref = local(now, tz).date()
        delta = (dt.date() - ref).days
        name = T("w.today") if delta == 0 else T("w.tomorrow") if delta == 1 else days_long[dt.weekday()]
        return f"{name}, {dt.day} {months[dt.month - 1]}"

    def day_row(d, i):
        de = describe(d.weather_code, True)
        dt = local(d.time + 43200, tz)
        daylight = ""
        if d.daylight is not None:
            mins = int(d.daylight // 60)
            daylight = T("w.daylight", h=mins // 60, m=mins % 60)
        hrs = [hour_row(h, 1) for h in fc.hourly if local(h.time, tz).date() == dt.date()]
        return {"label": day_label(d, i), "date": f"{dt.day} {months[dt.month - 1]}",
                "dayLong": days_long[dt.weekday()], "dayShort": days_short[dt.weekday()],
                "dateIso": dt.date().isoformat(), "icon": de["icon"], "condition": T("cond." + de["condition"]),
                "hi": tt(d.temp_max), "lo": tt(d.temp_min), "hiRaw": u.t(d.temp_max), "loRaw": u.t(d.temp_min),
                "feelsHi": tt(d.apparent_max), "feelsLo": tt(d.apparent_min),
                "hasFeels": d.apparent_max is not None or d.apparent_min is not None,
                "precip": n(d.precipitation_sum, 1), "precipRaw": d.precipitation_sum,
                "snow": n(d.snowfall_sum, 1), "snowRaw": d.snowfall_sum,
                "precipHours": n(d.precipitation_hours), "chance": n(d.precipitation_probability),
                "chanceRaw": d.precipitation_probability,
                "wind": ww(d.wind_max), "gusts": ww(d.gusts_max), "windDeg": d.wind_direction or 0,
                "windDir": T("dir." + compass(d.wind_direction)) if d.wind_direction is not None else "",
                "clouds": n(d.cloud_mean), "cloudsRaw": d.cloud_mean,
                "uv": n(d.uv_max, 1), "sunrise": hm(d.sunrise, tz), "sunset": hm(d.sunset, tz), "daylight": daylight,
                "lowConfidence": i >= 7, "hours": hrs}

    grid_m = None
    if fc.grid_lat is not None and fc.grid_lon is not None:
        grid_m = distance_km(fc.lat, fc.lon, fc.grid_lat, fc.grid_lon) * 1000
    fetched_local = local(fc.fetched_at, tz)
    fetched_txt = fetched_local.strftime("%H:%M") if fetched_local.date() == ldt.date() else \
        f"{fetched_local.day} {months[fetched_local.month - 1]} {fetched_local:%H:%M}"
    return {
        "current": cur,
        "units": u.labels(),
        "hours": [hour_row(h, i) for i, h in enumerate(hours)],
        "days": [day_row(d, i) for i, d in enumerate(days)],
        "moon": present_moon(now, fc.lat, fc.lon, tz, lang),
        "meta": {
            "provider": "Open-Meteo.com", "providerUrl": "https://open-meteo.com/", "license": "CC BY 4.0",
            "model": T("foot.model", model=fc.model), "fetched": fetched_txt, "fetchedAt": fc.fetched_at,
            "fetchedLine": T("foot.fetched", time=fetched_txt), "stale": now - fc.fetched_at > STALE_AFTER,
            "staleText": T("st.stale", time=fetched_txt),
            "grid": T("loc.grid", dist=distance(grid_m, lang), elev=n(fc.elevation)) if grid_m is not None else "",
            "timezone": T("foot.tz", tz=fc.timezone),
        },
    }


def present_snow(hours, days, now, tz, n, T, day_long):
    """The snow side of the rain/snow switch: fresh snow in the next 24 h, when most of it falls,
    snow on the ground and the next snowy day. `precipAuto` is the side the switch starts on:
    "snow" when at least SNOW_MIN cm is forecast for the next 24 hours, else "rain"."""
    vals = [h.snowfall for h in hours]
    known = [v for v in vals if v is not None]
    total = sum(known) if known else None
    peak = ""
    if total is not None and total >= SNOW_MIN:
        # the 3-hour window with the most snow
        best = max(range(max(1, len(vals) - 2)), key=lambda i: sum(v or 0 for v in vals[i:i + 3]))
        a, b = hours[best], hours[min(len(hours) - 1, best + 3)]
        peak = T("w.snow.peak", start=local(a.time, tz).strftime("%H"), end=local(b.time, tz).strftime("%H"))
    depth = next((h.snow_depth for h in hours if h.snow_depth is not None), None)
    nxt = ""
    if total is None or total < SNOW_MIN:
        later = next(((i, d) for i, d in enumerate(days) if d.time > now and (d.snowfall_sum or 0) >= SNOW_MIN), None)
        if later:
            nxt = T("w.snow.next", day=day_long(later[1], later[0]), cm=n(later[1].snowfall_sum, 0 if later[1].snowfall_sum >= 1 else 1))
        elif any(d.snowfall_sum is not None for d in days):
            nxt = T("w.snow.none")
    liquid = any((h.precipitation or 0) >= 0.1 and (h.snowfall or 0) < 0.1 for h in hours)
    return {
        "snow24": n(total, 0 if (total or 0) >= 1 or total == 0 else 1), "snow24Raw": total,
        "snowPeak": peak, "snowNext": nxt,
        "snowDepth": T("w.snow.depth", cm=n(depth * 100)) if depth is not None and depth >= 0.005 else "",
        "precipAuto": "snow" if total is not None and total >= SNOW_MIN else "rain",
        "rainAlso": liquid,
    }


_PRINCIPAL = {moon.NEW: 0, moon.FIRST: 2, moon.FULL: 4, moon.LAST: 6}
_BETWEEN = {moon.NEW: 1, moon.FIRST: 3, moon.FULL: 5, moon.LAST: 7}


def present_moon(now, lat, lon, tz, lang="pl"):
    """The Moon tile: phase (named after the principal phase falling on today's local date, else
    the stretch between two of them), illumination, next full/new moon, today's arc in the sky and
    a strip of phase images for today + 7 days. Everything is computed locally."""
    T = lambda k, **kw: strings.t(lang, k, **kw)  # noqa: E731
    today = local(now, tz).date()
    ev = moon.events(now - 9 * 86400, now + 32 * 86400)
    on_today = [(t, q) for t, q in ev if local(t, tz).date() == today]
    if on_today:
        phase = _PRINCIPAL[on_today[0][1]]
    else:
        last = max(((t, q) for t, q in ev if t <= now), default=(None, moon.NEW))
        phase = _BETWEEN[last[1]]

    def soon():
        nxt = [(t, q) for t, q in ev if q in (moon.NEW, moon.FULL) and local(t, tz).date() >= today]
        if not nxt:
            return ""
        t, q = nxt[0]
        what = "full" if q == moon.FULL else "new"
        days = (local(t, tz).date() - today).days
        if days == 0:
            return T(f"moon.{what}.today", time=hm(t, tz))
        if days == 1:
            return T(f"moon.{what}.tomorrow")
        return T(f"moon.{what}.in", n=days)

    midnight = datetime(today.year, today.month, today.day, tzinfo=tz).timestamp()
    sk = moon.sky(now, lat, lon, day_start=midnight)

    def hm_day(t):
        """HH:MM, with "jutro"/"wczoraj" when the time is not on today's local date."""
        if not t:
            return DASH
        days = (local(t, tz).date() - today).days
        pre = {1: T("moon.tomorrow") + " ", -1: T("moon.yesterday") + " "}.get(days, "")
        return pre + hm(t, tz)

    if sk["up"]:
        where = T("moon.up")
    elif sk["gone"]:
        where = T("moon.gone", when=hm_day(sk["next_rise"]))
    else:
        where = T("moon.down")
    ill = moon.illumination(now) * 100
    strip = []
    for i in range(14):
        d = today + timedelta(days=i)
        noon = datetime(d.year, d.month, d.day, 12, tzinfo=tz).timestamp()
        strip.append({"label": T("w.today") if i == 0 else strings.DAYS_SHORT[lang][d.weekday()],
                      "frame": moon.frame(noon)})
    months = strings.MONTHS[lang]

    def when(t):
        d = local(t, tz)
        return f"{strings.DAYS_SHORT[lang][d.weekday()]} {d.day} {months[d.month - 1]} · {d:%H:%M}"

    upcoming = [{"name": T(f"moon.p{_PRINCIPAL[q]}"), "when": when(t), "frame": moon.frame(t + 60)}
                for t, q in ev if t > now][:4]
    prev_new = moon.lunation(now)[0]
    km = int(round(moon.distance_km(now) / 100.0) * 100)
    return {
        "pct": num(ill, 0, lang), "pctRaw": ill,
        "age": T("moon.ageVal", d=num((now - prev_new) / 86400, 1, lang)),
        "distance": (f"{km:,}".replace(",", "\u202f") if lang == "pl" else f"{km:,}") + " km",
        "next": upcoming, "strip14": strip,
        "phase": T(f"moon.p{phase}"), "phaseIndex": phase, "soon": soon(),
        "frame": moon.frame(now), "mirror": lat < 0,
        "up": sk["up"], "progress": sk["progress"], "gone": sk["gone"],
        "rise": hm_day(sk["rise"]), "set": hm_day(sk["set"]),
        "where": where,
        "strip": strip[:8],
    }
