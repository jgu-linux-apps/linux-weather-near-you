"""Offline place names from GeoNames cities1000 (CC BY 4.0), data/places.tsv.gz.

nearest() names the town around a GeoClue fix without sending the coordinates anywhere.
The file is loaded on first use and indexed in 1° cells, so a lookup only scans the cells
around the point (a few hundred towns) instead of all 170 000.
"""
import gzip
import math
import os
import threading

from .geo import distance_km

_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "places.tsv.gz")
_cells = None
_lock = threading.Lock()


def _load(path=_PATH):
    cells = {}
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                if line.startswith("#"):
                    continue
                parts = line.rstrip("\n").split("\t")
                if len(parts) != 5:
                    continue
                name, lat, lon, cc, pop = parts
                try:
                    lat, lon, pop = float(lat), float(lon), int(pop)
                except ValueError:
                    continue
                cells.setdefault((math.floor(lat), math.floor(lon)), []).append((name, lat, lon, cc, pop))
    except OSError:
        return {}
    return cells


def _index():
    global _cells
    with _lock:
        if _cells is None:
            _cells = _load()
        return _cells


def nearest(lat, lon, max_km=15.0):
    """Closest town with ≥1000 inhabitants: dict(name, lat, lon, country, population, km) or None."""
    cells = _index()
    if not cells:
        return None
    best, best_d = None, max_km
    ci, cj = math.floor(lat), math.floor(lon)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            for name, plat, plon, cc, pop in cells.get((ci + di, cj + dj), ()):
                d = distance_km(lat, lon, plat, plon)
                if d < best_d:
                    best, best_d = (name, plat, plon, cc, pop), d
    if best is None:
        return None
    name, plat, plon, cc, pop = best
    return {"name": name, "lat": plat, "lon": plon, "country": cc, "population": pop, "km": round(best_d, 2)}


def in_bbox(south, west, north, east, min_pop=0):
    """Towns inside a box (west < east, no date-line wrap)."""
    cells = _index()
    out = []
    for ci in range(math.floor(south), math.floor(north) + 1):
        for cj in range(math.floor(west), math.floor(east) + 1):
            for name, plat, plon, cc, pop in cells.get((ci, cj), ()):
                if pop >= min_pop and south <= plat <= north and west <= plon <= east:
                    out.append({"name": name, "lat": plat, "lon": plon, "country": cc, "population": pop})
    return out


def available():
    return bool(_index())
