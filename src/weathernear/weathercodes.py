"""WMO weather interpretation codes (as used by Open-Meteo) → condition, icon and background.

`condition` is a key into strings.py (cond.*), `icon` a file in icons/weather/, `sky` the
background family used by the UI (sun, clouds, rain, storm, snow, fog, night).
"""

# code: (condition key, icon (day), icon (night), sky (day))
CODES = {
    0: ("clear", "sun", "moon", "sun"),
    1: ("mainly_clear", "sun", "moon", "sun"),
    2: ("partly_cloudy", "partly-day", "partly-night", "sun"),
    3: ("overcast", "clouds", "clouds", "clouds"),
    45: ("fog", "fog", "fog", "fog"),
    48: ("rime_fog", "fog", "fog", "fog"),
    51: ("drizzle_light", "drizzle", "drizzle", "rain"),
    53: ("drizzle", "drizzle", "drizzle", "rain"),
    55: ("drizzle_dense", "drizzle", "drizzle", "rain"),
    56: ("freezing_drizzle", "sleet", "sleet", "rain"),
    57: ("freezing_drizzle_dense", "sleet", "sleet", "rain"),
    61: ("rain_light", "rain", "rain", "rain"),
    63: ("rain", "rain", "rain", "rain"),
    65: ("rain_heavy", "rain", "rain", "rain"),
    66: ("freezing_rain", "sleet", "sleet", "rain"),
    67: ("freezing_rain_heavy", "sleet", "sleet", "rain"),
    71: ("snow_light", "snow", "snow", "snow"),
    73: ("snow", "snow", "snow", "snow"),
    75: ("snow_heavy", "snow", "snow", "snow"),
    77: ("snow_grains", "snow", "snow", "snow"),
    80: ("showers_light", "rain", "rain", "rain"),
    81: ("showers", "rain", "rain", "rain"),
    82: ("showers_violent", "rain", "rain", "storm"),
    85: ("snow_showers", "snow", "snow", "snow"),
    86: ("snow_showers_heavy", "snow", "snow", "snow"),
    95: ("thunderstorm", "storm", "storm", "storm"),
    96: ("thunderstorm_hail", "storm", "storm", "storm"),
    99: ("thunderstorm_hail_heavy", "storm", "storm", "storm"),
}

UNKNOWN = ("unknown", "clouds", "clouds", "clouds")

# codes that mean something falls (drizzle, rain, snow, showers, thunderstorm)
PRECIP = frozenset(c for c in CODES if 51 <= c <= 99)
# Open-Meteo amounts come rounded to 0.1 mm: a precipitation code with 0.0 mm is a trace (< 0.1 mm)
TRACE_BELOW = 0.1


def is_precip(code):
    return code in PRECIP


def is_trace(code, mm):
    """The model says it rains/snows, but less than the smallest amount it reports."""
    return code in PRECIP and mm is not None and mm < TRACE_BELOW


def describe(code, is_day=True):
    """Return dict(condition, icon, sky) for a WMO code; unknown codes say so instead of guessing."""
    try:
        cond, day_icon, night_icon, sky = CODES.get(int(code), UNKNOWN)
    except (TypeError, ValueError):
        cond, day_icon, night_icon, sky = UNKNOWN
    if not is_day and sky in ("sun",):
        sky = "night"
    return {"condition": cond, "icon": day_icon if is_day else night_icon, "sky": sky}
