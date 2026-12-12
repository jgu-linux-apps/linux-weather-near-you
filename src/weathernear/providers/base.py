"""Provider-neutral forecast model.

Every Forecast carries who made it (provider, model), when it was fetched and for which point,
so the UI never shows a value without its source. Missing values stay None: the UI shows "—",
never a made-up number. Data of different providers is never merged into one Forecast.
"""
from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass
class Current:
    time: int                                  # unix seconds (UTC)
    temperature: Optional[float] = None        # °C
    apparent: Optional[float] = None           # °C
    humidity: Optional[float] = None           # %
    dew_point: Optional[float] = None          # °C
    precipitation: Optional[float] = None      # mm (in the current interval)
    snowfall: Optional[float] = None           # cm
    weather_code: Optional[int] = None
    cloud_cover: Optional[float] = None        # %
    pressure: Optional[float] = None           # hPa (sea level)
    wind_speed: Optional[float] = None         # km/h
    wind_direction: Optional[float] = None     # ° (from)
    wind_gusts: Optional[float] = None         # km/h
    visibility: Optional[float] = None         # m
    uv_index: Optional[float] = None
    is_day: Optional[bool] = None


@dataclass
class Hour:
    time: int
    temperature: Optional[float] = None
    apparent: Optional[float] = None
    humidity: Optional[float] = None
    dew_point: Optional[float] = None
    precipitation_probability: Optional[float] = None
    precipitation: Optional[float] = None
    snowfall: Optional[float] = None
    weather_code: Optional[int] = None
    pressure: Optional[float] = None
    cloud_cover: Optional[float] = None
    cloud_low: Optional[float] = None
    cloud_mid: Optional[float] = None
    cloud_high: Optional[float] = None
    visibility: Optional[float] = None
    wind_speed: Optional[float] = None
    wind_direction: Optional[float] = None
    wind_gusts: Optional[float] = None
    uv_index: Optional[float] = None
    is_day: Optional[bool] = None
    snow_depth: Optional[float] = None         # m of snow on the ground


@dataclass
class Day:
    time: int                                  # local midnight as unix seconds
    weather_code: Optional[int] = None
    temp_max: Optional[float] = None
    temp_min: Optional[float] = None
    apparent_max: Optional[float] = None
    apparent_min: Optional[float] = None
    sunrise: Optional[int] = None
    sunset: Optional[int] = None
    daylight: Optional[float] = None           # seconds
    uv_max: Optional[float] = None
    precipitation_sum: Optional[float] = None
    precipitation_hours: Optional[float] = None
    precipitation_probability: Optional[float] = None
    wind_max: Optional[float] = None
    gusts_max: Optional[float] = None
    wind_direction: Optional[float] = None
    cloud_mean: Optional[float] = None         # %
    snowfall_sum: Optional[float] = None       # cm of fresh snow


@dataclass
class Quarter:
    time: int
    precipitation: Optional[float] = None      # mm in 15 min
    weather_code: Optional[int] = None         # WMO code for those 15 min (trace precipitation)


@dataclass
class Forecast:
    provider: str                              # "open-meteo"
    model: str                                 # e.g. "best_match"
    fetched_at: int                            # unix seconds when we received it
    lat: float                                 # point we asked for
    lon: float
    grid_lat: Optional[float] = None           # point the model actually used
    grid_lon: Optional[float] = None
    elevation: Optional[float] = None          # m, the elevation the provider used
    timezone: str = "UTC"
    utc_offset: int = 0                        # seconds
    current: Optional[Current] = None
    hourly: list = field(default_factory=list)
    daily: list = field(default_factory=list)
    quarters: list = field(default_factory=list)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        d = dict(d)
        cur = d.pop("current", None)
        hourly = [Hour(**h) for h in d.pop("hourly", [])]
        daily = [Day(**x) for x in d.pop("daily", [])]
        quarters = [Quarter(**q) for q in d.pop("quarters", [])]
        return cls(current=Current(**cur) if cur else None, hourly=hourly, daily=daily,
                   quarters=quarters, **d)

    def is_empty(self):
        return self.current is None and not self.hourly and not self.daily


class Provider:
    """Interface of a forecast source. fetch() runs in a worker thread."""
    id = ""
    name = ""
    attribution = ""          # text shown next to the data
    attribution_url = ""
    min_interval = 600        # never ask the service more often for the same point (s)

    def fetch(self, lat, lon, previous=None):  # pragma: no cover - interface
        raise NotImplementedError
