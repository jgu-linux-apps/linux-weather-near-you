"""Open-Meteo forecast (https://open-meteo.com), free for non-commercial use, data CC BY 4.0.

One request returns current conditions, 14 days hour by hour, 14 daily summaries and 4 hours in 15-minute steps for the
exact coordinates (Open-Meteo picks the best model for the point and corrects temperature for the
point's elevation with a 90 m terrain model). Times come as unix seconds (timeformat=unixtime), so
no local-time string parsing; utc_offset_seconds gives the point's time zone.
"""
import math
import time

from .. import http
from .base import Current, Day, Forecast, Hour, Provider, Quarter

URL = "https://api.open-meteo.com/v1/forecast"

CURRENT = ("temperature_2m", "apparent_temperature", "relative_humidity_2m", "dew_point_2m", "precipitation",
           "snowfall", "weather_code", "cloud_cover", "pressure_msl", "wind_speed_10m", "wind_direction_10m",
           "wind_gusts_10m", "visibility", "uv_index", "is_day")
HOURLY = ("temperature_2m", "apparent_temperature", "relative_humidity_2m", "dew_point_2m",
          "precipitation_probability", "precipitation", "snowfall", "weather_code", "pressure_msl", "cloud_cover",
          "cloud_cover_low", "cloud_cover_mid", "cloud_cover_high", "visibility", "wind_speed_10m",
          "wind_direction_10m", "wind_gusts_10m", "uv_index", "is_day", "snow_depth")
DAILY = ("weather_code", "temperature_2m_max", "temperature_2m_min", "apparent_temperature_max",
         "apparent_temperature_min", "sunrise", "sunset", "daylight_duration", "uv_index_max", "precipitation_sum",
         "precipitation_hours", "precipitation_probability_max", "wind_speed_10m_max", "wind_gusts_10m_max",
         "wind_direction_10m_dominant", "cloud_cover_mean", "snowfall_sum")

# API field → our field
CUR_MAP = {"temperature_2m": "temperature", "apparent_temperature": "apparent", "relative_humidity_2m": "humidity",
           "dew_point_2m": "dew_point", "precipitation": "precipitation", "snowfall": "snowfall",
           "weather_code": "weather_code", "cloud_cover": "cloud_cover", "pressure_msl": "pressure",
           "wind_speed_10m": "wind_speed", "wind_direction_10m": "wind_direction", "wind_gusts_10m": "wind_gusts",
           "visibility": "visibility", "uv_index": "uv_index", "is_day": "is_day"}
HOUR_MAP = {**CUR_MAP, "precipitation_probability": "precipitation_probability", "cloud_cover_low": "cloud_low",
            "cloud_cover_mid": "cloud_mid", "cloud_cover_high": "cloud_high", "snow_depth": "snow_depth"}
DAY_MAP = {"weather_code": "weather_code", "temperature_2m_max": "temp_max", "temperature_2m_min": "temp_min",
           "apparent_temperature_max": "apparent_max", "apparent_temperature_min": "apparent_min",
           "sunrise": "sunrise", "sunset": "sunset", "daylight_duration": "daylight", "uv_index_max": "uv_max",
           "precipitation_sum": "precipitation_sum", "precipitation_hours": "precipitation_hours",
           "precipitation_probability_max": "precipitation_probability", "wind_speed_10m_max": "wind_max",
           "wind_gusts_10m_max": "gusts_max", "wind_direction_10m_dominant": "wind_direction",
           "cloud_cover_mean": "cloud_mean", "snowfall_sum": "snowfall_sum"}
INT_FIELDS = {"weather_code", "sunrise", "sunset", "time"}


def build_params(lat, lon):
    return {
        "latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}",
        "timezone": "auto", "timeformat": "unixtime",
        "forecast_days": 14, "forecast_minutely_15": 16,      # hourly for all 14 days (day details)
        "current": ",".join(CURRENT), "hourly": ",".join(HOURLY), "daily": ",".join(DAILY),
        "minutely_15": "precipitation,weather_code",
        "wind_speed_unit": "kmh", "temperature_unit": "celsius", "precipitation_unit": "mm",
    }


def _num(v, field):
    if v is None or isinstance(v, bool):
        return v
    if not isinstance(v, (int, float)) or not math.isfinite(v):
        raise http.InvalidData(f"{field}: not a number")
    if field in INT_FIELDS:
        return int(v)
    if field == "is_day":
        return bool(v)
    return float(v)


def _series(block, mapping, cls, name):
    """Turn {"time": [...], "x": [...]} into a list of cls; all arrays must be as long as time."""
    if not block:
        return []
    if not isinstance(block, dict) or not isinstance(block.get("time"), list):
        raise http.InvalidData(f"{name}: no time axis")
    times = block["time"]
    out = [{"time": _num(t, "time")} for t in times]
    for api_key, ours in mapping.items():
        values = block.get(api_key)
        if values is None:
            continue
        if not isinstance(values, list) or len(values) != len(times):
            raise http.InvalidData(f"{name}.{api_key}: length differs from time axis")
        for row, v in zip(out, values):
            row[ours] = _num(v, ours)
    if any(r["time"] is None for r in out):
        raise http.InvalidData(f"{name}: empty time")
    return [cls(**r) for r in out]


def parse(data, lat, lon, fetched_at=None):
    """Open-Meteo JSON → Forecast. Raises http.InvalidData when the payload is unusable."""
    if not isinstance(data, dict):
        raise http.InvalidData("payload is not an object")
    if data.get("error"):
        raise http.ApiError(400, str(data.get("reason") or ""))
    cur = None
    if isinstance(data.get("current"), dict):
        c = data["current"]
        if c.get("time") is None:
            raise http.InvalidData("current: no time")
        cur = Current(time=_num(c["time"], "time"),
                      **{ours: _num(c.get(k), ours) for k, ours in CUR_MAP.items() if k in c})
    fc = Forecast(
        provider=OpenMeteo.id, model="best_match",
        fetched_at=int(fetched_at if fetched_at is not None else time.time()),
        lat=lat, lon=lon,
        grid_lat=_num(data.get("latitude"), "grid_lat"), grid_lon=_num(data.get("longitude"), "grid_lon"),
        elevation=_num(data.get("elevation"), "elevation"),
        timezone=str(data.get("timezone") or "UTC"),
        utc_offset=int(_num(data.get("utc_offset_seconds"), "utc_offset") or 0),
        current=cur,
        hourly=_series(data.get("hourly"), HOUR_MAP, Hour, "hourly"),
        daily=_series(data.get("daily"), DAY_MAP, Day, "daily"),
        quarters=_series(data.get("minutely_15"), {"precipitation": "precipitation",
                                                     "weather_code": "weather_code"}, Quarter, "minutely_15"),
    )
    if fc.is_empty():
        raise http.InvalidData("forecast is empty")
    return fc


class OpenMeteo(Provider):
    id = "open-meteo"
    name = "Open-Meteo"
    attribution = "Weather data by Open-Meteo.com (CC BY 4.0)"
    attribution_url = "https://open-meteo.com/"
    min_interval = 600

    def __init__(self, get_json=http.get_json):
        self._get = get_json

    def fetch(self, lat, lon, previous=None):
        resp = self._get(URL, build_params(lat, lon))
        return parse(resp.data, lat, lon), resp.data
