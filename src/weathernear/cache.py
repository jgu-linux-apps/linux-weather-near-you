"""Forecast cache in ~/.cache/linux-weather-near-you/forecast/.

One file per provider and point, the point rounded to 3 decimals (~100 m), holding the parsed
Forecast. It lets the app start instantly and keep working offline with the last data, always
shown with its fetch time. A damaged file is ignored (renamed *.bad), never fatal.
"""
import json
import logging
import os
import time

from .paths import cache_dir, write_atomic
from .providers.base import Forecast

log = logging.getLogger(__name__)
FORMAT = 2          # 2: hourly for 14 days + daily cloud_mean (0.0.3)
KEEP_DAYS = 15          # older than the longest forecast: useless, removed by prune()


def point_key(lat, lon):
    return f"{lat:.3f}_{lon:.3f}".replace("-", "m")


class ForecastCache:
    def __init__(self, root=None):
        self.root = root or os.path.join(cache_dir(), "forecast")

    def _path(self, provider, lat, lon):
        return os.path.join(self.root, f"{provider}_{point_key(lat, lon)}.json")

    def save(self, fc: Forecast):
        try:
            write_atomic(self._path(fc.provider, fc.lat, fc.lon),
                         json.dumps({"format": FORMAT, "forecast": fc.to_dict()}, separators=(",", ":")))
        except OSError as e:
            log.warning("cache write failed: %s", e)

    def load(self, provider, lat, lon):
        path = self._path(provider, lat, lon)
        try:
            with open(path, encoding="utf-8") as f:
                blob = json.load(f)
            if blob.get("format") != FORMAT:
                return None
            fc = Forecast.from_dict(blob["forecast"])
            if fc.is_empty():
                return None
            return fc
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            log.warning("cache file %s unreadable (%s), ignoring it", path, e)
            try:
                os.replace(path, path + ".bad")
            except OSError:
                pass
            return None

    def prune(self, now=None):
        now = now or time.time()
        try:
            names = os.listdir(self.root)
        except OSError:
            return 0
        removed = 0
        for name in names:
            p = os.path.join(self.root, name)
            try:
                if now - os.path.getmtime(p) > KEEP_DAYS * 86400:
                    os.remove(p)
                    removed += 1
            except OSError:
                pass
        return removed
