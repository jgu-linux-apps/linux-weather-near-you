"""Weather map: offline base map, forecast grid, radar frames, colour fields.

Projection: Web Mercator around the shown place (the radar tiles use it too, so layers line up).
A view is (lat0, lon0, span_lon, w, h): span_lon degrees of longitude across w pixels.

* base map: Natural Earth 10m (public domain, data/basemap.json.gz), cut into 2° cells;
* towns: GeoNames (data/places.tsv.gz);
* forecast: Open-Meteo, one request for a GRID × GRID set of points, 25 hours;
* radar: RainViewer (past ~2 h, zoom ≤ 7), "Weather data by RainViewer".
"""
import gzip
import json
import math
import os
import threading
import time

from . import http, places_db
from .paths import cache_dir, write_atomic
from .weathercodes import is_trace

_BASE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "basemap.json.gz")
_base = None
_base_lock = threading.Lock()

GRID = 9                     # forecast points per side
TRACE = 0.04                 # stand-in mm for "precipitation code, 0.0 mm": a faint glow, "< 0,1 mm"
GRID_TTL = 3600              # s, the forecast grid is reused for an hour
RADAR_ZOOM = 7               # RainViewer free tier maximum
RADAR_URL = "https://api.rainviewer.com/public/weather-maps.json"
RADAR_TTL = 300


# ---- projection -------------------------------------------------------------------------------
def merc(lat):
    lat = max(-85.0, min(85.0, lat))
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def inv_merc(m):
    return math.degrees(2 * math.atan(math.exp(math.radians(m))) - math.pi / 2)


class View:
    def __init__(self, lat0, lon0, span_lon, w, h):
        self.lat0, self.lon0, self.span, self.w, self.h = lat0, lon0, span_lon, max(1, w), max(1, h)
        self.k = self.w / span_lon                     # px per degree of longitude (and of Mercator y)
        self.m0 = merc(lat0)

    def xy(self, lat, lon):
        return (lon - self.lon0) * self.k + self.w / 2, (self.m0 - merc(lat)) * self.k + self.h / 2

    def bounds(self, margin=0.0):
        """(south, west, north, east) in degrees, optionally enlarged by `margin` of the size."""
        mx = self.span * (0.5 + margin)
        my = self.h / self.k * (0.5 + margin)
        return inv_merc(self.m0 - my), self.lon0 - mx, inv_merc(self.m0 + my), self.lon0 + mx


# ---- base map ---------------------------------------------------------------------------------
def _load_base():
    global _base
    with _base_lock:
        if _base is None:
            try:
                with gzip.open(_BASE_PATH, "rt", encoding="utf-8") as f:
                    _base = json.load(f)
            except (OSError, ValueError):
                _base = {"cell": 2, "scale": 1000, "cells": {}}
        return _base


def base_map(view):
    """SVG path strings in view pixels: land, lake (filled), coast, border (lines) + towns."""
    base = _load_base()
    cell, sc = base["cell"], base["scale"]
    s, w, n, e = view.bounds(0.05)
    out = {"land": [], "lake": [], "coast": [], "border": []}
    for cx in range(math.floor(w / cell), math.floor(e / cell) + 1):
        for cy in range(math.floor(s / cell), math.floor(n / cell) + 1):
            c = base["cells"].get(f"{cx}_{cy}")
            if not c:
                continue
            for layer, rings in c.items():
                closed = layer in ("land", "lake")
                for r in rings:
                    pts = [view.xy(r[i + 1] / sc, r[i] / sc) for i in range(0, len(r), 2)]
                    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
                    out[layer].append(d + (" Z" if closed else ""))
    paths = {k: " ".join(v) for k, v in out.items()}
    paths["towns"] = towns(view)
    return paths


def towns(view, limit=14):
    """Biggest towns in view, keeping labels apart (≥ 90 px)."""
    s, w, n, e = view.bounds(-0.04)
    cand = sorted(places_db.in_bbox(s, w, n, e, min_pop=8000), key=lambda p: -p["population"])
    out = []
    for p in cand:
        x, y = view.xy(p["lat"], p["lon"])
        if all((x - q["x"]) ** 2 + (y - q["y"]) ** 2 > 90 ** 2 for q in out):
            out.append({"name": p["name"], "x": round(x, 1), "y": round(y, 1), "big": p["population"] >= 200000,
                        "lat": p["lat"], "lon": p["lon"]})
        if len(out) >= limit:
            break
    return out


# ---- forecast grid ----------------------------------------------------------------------------
_grid_cache = {}


def grid_points(view, n=GRID):
    s, w, nn, e = view.bounds(0.08)
    lats = [s + (nn - s) * i / (n - 1) for i in range(n)]          # south → north
    lons = [w + (e - w) * j / (n - 1) for j in range(n)]           # west → east
    return lats, lons


def _disk_path():
    return os.path.join(cache_dir(), "map-grid.json")


def _disk_load(key, disk):
    """The last grid from disk (81 points count as 81 API calls: a restart must not refetch it)."""
    if not disk:
        return None
    try:
        with open(_disk_path(), encoding="utf-8") as f:
            blob = json.load(f)
        return blob["grid"] if blob.get("key") == list(key) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def fetch_grid(view, get_json=http.get_json, now=None, disk=True):
    """Open-Meteo for GRID×GRID points, next 25 hours. Values: [hour][row south→north][col west→east]."""
    lats, lons = grid_points(view)
    key = (round(view.lat0, 1), round(view.lon0, 1), round(view.span, 1), round(view.h / view.w, 2))
    now = now or time.time()
    hit = _grid_cache.get(key) or _disk_load(key, disk)
    if hit and now - hit["fetched"] < GRID_TTL and "snow" in hit:     # grids from before 0.1.17 have no snow
        _grid_cache[key] = hit
        return hit
    pts = [(la, lo) for la in lats for lo in lons]
    params = {
        "latitude": ",".join(f"{p[0]:.3f}" for p in pts), "longitude": ",".join(f"{p[1]:.3f}" for p in pts),
        "hourly": "temperature_2m,precipitation,wind_speed_10m,wind_direction_10m,cloud_cover,cape,lightning_potential,weather_code,snowfall",
        "forecast_hours": 25, "timeformat": "unixtime", "timezone": "auto",
        "wind_speed_unit": "kmh",
    }
    data = get_json("https://api.open-meteo.com/v1/forecast", params).data
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or len(data) != len(pts):
        raise http.InvalidData("map grid: unexpected number of points")
    times = data[0]["hourly"]["time"]
    nh = len(times)

    def field(name):
        out = []
        for hi in range(nh):
            rows = []
            for i in range(GRID):
                row = []
                for j in range(GRID):
                    v = data[i * GRID + j]["hourly"].get(name, [None] * nh)
                    row.append(v[hi] if hi < len(v) else None)
                rows.append(row)
            out.append(rows)
        return out
    res = {"fetched": now, "times": times, "lats": lats, "lons": lons, "utc_offset": data[0].get("utc_offset_seconds", 0),
           "temp": field("temperature_2m"), "precip": field("precipitation"), "wind": field("wind_speed_10m"),
           "dir": field("wind_direction_10m"), "clouds": field("cloud_cover"),
           "snow": field("snowfall")}
    cape, lpi, wc = field("cape"), field("lightning_potential"), field("weather_code")
    # a precipitation code with 0.0 mm (amounts are rounded to 0.1 mm) is drawn as a faint trace
    res["precip"] = [[[TRACE if is_trace(wc[h][i][j], res["precip"][h][i][j]) else res["precip"][h][i][j]
                       for j in range(GRID)] for i in range(GRID)] for h in range(nh)]
    res["storm"] = [[[storm_risk(cape[h][i][j], lpi[h][i][j], wc[h][i][j]) for j in range(GRID)] for i in range(GRID)]
                    for h in range(nh)]
    _grid_cache.clear()
    _grid_cache[key] = res
    if disk:
        try:
            write_atomic(_disk_path(), json.dumps({"key": list(key), "grid": res}, separators=(",", ":")))
        except OSError:
            pass
    return res


def storm_risk(cape, lpi, code):
    """0 none … 3 thunderstorm forecast; None when nothing is known for the point."""
    if cape is None and lpi is None and code is None:
        return None
    if code in (95, 96, 99):
        return 3.0
    if (lpi or 0) >= 2 or (cape or 0) >= 1000:
        return 2.0
    if (lpi or 0) >= 0.5 or (cape or 0) >= 400:
        return 1.0
    return 0.0


def sample(grid, layer, hour, lat, lon):
    """Bilinear value of a grid layer at a point (None outside the grid or with gaps)."""
    lats, lons, n = grid["lats"], grid["lons"], GRID
    if not (lats[0] <= lat <= lats[-1] and lons[0] <= lon <= lons[-1]):
        return None
    gy = (lat - lats[0]) / (lats[-1] - lats[0]) * (n - 1)
    gx = (lon - lons[0]) / (lons[-1] - lons[0]) * (n - 1)
    i, j = min(n - 2, int(gy)), min(n - 2, int(gx))
    fy, fx = gy - i, gx - j
    src = grid[layer][hour]
    q = [src[i][j], src[i][j + 1], src[i + 1][j], src[i + 1][j + 1]]
    if any(v is None for v in q):
        return None
    return (q[0] * (1 - fx) + q[1] * fx) * (1 - fy) + (q[2] * (1 - fx) + q[3] * fx) * fy


COMPASS8 = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def storms_near(grid, lat0, lon0, radius_km=100):
    """Per hour: nearest grid point with risk ≥ 2 within radius → {hour, risk, km, dir} or None."""
    from .geo import distance_km
    out = []
    for h in range(len(grid["times"])):
        best = None
        for i, la in enumerate(grid["lats"]):
            for j, lo in enumerate(grid["lons"]):
                r = grid["storm"][h][i][j]
                if r is None or r < 2:
                    continue
                d = distance_km(lat0, lon0, la, lo)
                if d <= radius_km and (best is None or (r, -d) > (best["risk"], -best["km"])):
                    brg = (math.degrees(math.atan2((lo - lon0) * math.cos(math.radians(lat0)), la - lat0)) + 360) % 360
                    best = {"hour": h, "risk": r, "km": round(d), "dir": COMPASS8[int(brg / 45 + 0.5) % 8]}
        out.append(best)
    return out


def wind_uv(grid, hour):
    """Screen-space wind (east +, down +) in km/h, flattened rows north→south for the particles."""
    u, v = [], []
    for i in reversed(range(GRID)):                 # north first = top of the screen
        for j in range(GRID):
            s = grid["wind"][hour][i][j]
            d = grid["dir"][hour][i][j]
            if s is None or d is None:
                u.append(0.0)
                v.append(0.0)
                continue
            a = math.radians(d)                         # direction the wind comes FROM
            u.append(-s * math.sin(a))
            v.append(s * math.cos(a))                   # blowing south → down the screen
    return u, v


# ---- colour fields ----------------------------------------------------------------------------
SCALES = {
    # value, (r, g, b, a)
    "precip": [(0.0, (90, 160, 255, 0)), (0.015, (90, 160, 255, 0)), (TRACE, (110, 170, 255, 60)), (0.05, (100, 165, 255, 70)), (0.2, (80, 160, 255, 120)), (1.0, (40, 110, 240, 170)),
               (3.0, (40, 200, 150, 190)), (6.0, (250, 210, 60, 205)), (12.0, (250, 120, 40, 215)), (25.0, (220, 40, 80, 225))],
    # fresh snow, cm/h: pale blue to white (1 cm of snow ≈ 1 mm of water, so its own scale)
    "snow": [(0.0, (200, 215, 255, 0)), (0.05, (200, 215, 255, 0)), (0.1, (190, 205, 255, 90)), (0.5, (160, 185, 255, 140)),
             (1.0, (130, 160, 250, 175)), (2.0, (210, 220, 255, 205)), (4.0, (250, 252, 255, 225))],
    "temp": [(-20, (90, 60, 200, 150)), (-10, (70, 120, 240, 150)), (0, (110, 200, 250, 145)), (8, (110, 220, 160, 140)),
             (15, (240, 220, 90, 145)), (22, (250, 160, 60, 150)), (30, (235, 70, 60, 160)), (40, (170, 30, 90, 170))],
    "wind": [(0, (120, 200, 220, 0)), (10, (120, 200, 220, 60)), (25, (80, 200, 180, 110)), (45, (240, 200, 80, 140)),
             (70, (240, 110, 60, 165)), (100, (200, 40, 120, 185))],
    "storm": [(0, (250, 220, 80, 0)), (0.5, (250, 220, 80, 0)), (1, (250, 210, 70, 110)), (2, (250, 130, 50, 170)),
              (3, (220, 40, 140, 210))],
    "clouds": [(0, (200, 208, 222, 0)), (20, (200, 208, 222, 0)), (60, (178, 188, 206, 120)), (100, (140, 152, 176, 175))],
}


def colour(layer, v):
    sc = SCALES[layer]
    if v is None:
        return (0, 0, 0, 0)
    if v <= sc[0][0]:
        return sc[0][1]
    for (a, ca), (b, cb) in zip(sc, sc[1:]):
        if v <= b:
            t = (v - a) / ((b - a) or 1)
            return tuple(round(ca[k] + (cb[k] - ca[k]) * t) for k in range(4))
    return sc[-1][1]


def blend(grid, layer, hour, t):
    """Values between `hour` and `hour + 1` (t = 0…1): the forecast interpolated in time."""
    a = grid[layer][hour]
    if t <= 0 or hour + 1 >= len(grid[layer]):
        return a
    b = grid[layer][hour + 1]
    return [[None if x is None or y is None else x + (y - x) * t for x, y in zip(ra, rb)] for ra, rb in zip(a, b)]


def field_values(grid, layer, hour, size=72, t=0.0):
    """Bilinear upsampling of the GRID×GRID values to size×size, rows north→south (None stays None)."""
    src = blend(grid, layer, hour, t)
    out = []
    for yi in range(size):
        gy = (1 - yi / (size - 1)) * (GRID - 1)      # top = north = last row
        i0 = min(GRID - 2, int(gy))
        fy = gy - i0
        row = []
        for xi in range(size):
            gx = xi / (size - 1) * (GRID - 1)
            j0 = min(GRID - 2, int(gx))
            fx = gx - j0
            q = [src[i0][j0], src[i0][j0 + 1], src[i0 + 1][j0], src[i0 + 1][j0 + 1]]
            if any(x is None for x in q):
                row.append(None)
                continue
            top = q[0] + (q[1] - q[0]) * fx
            bot = q[2] + (q[3] - q[2]) * fx
            row.append(top + (bot - top) * fy)
        out.append(row)
    return out


def legend(layer):
    return [{"value": v, "color": "#%02x%02x%02x" % c[:3], "alpha": c[3] / 255} for v, c in SCALES[layer]
            if (c[3] > 0 or v == SCALES[layer][-1][0]) and not (layer == "precip" and v < 0.2)]


# ---- radar ------------------------------------------------------------------------------------
_radar_cache = {}


def radar_frames(get_json=http.get_json, now=None):
    now = now or time.time()
    if _radar_cache.get("at", 0) > now - RADAR_TTL:
        return _radar_cache["data"]
    data = get_json(RADAR_URL).data
    host = data.get("host") if isinstance(data, dict) else None
    past = ((data or {}).get("radar") or {}).get("past") or []
    frames = [{"time": int(f["time"]), "path": str(f["path"])} for f in past
              if isinstance(f, dict) and "time" in f and "path" in f]
    if not host or not frames:
        raise http.InvalidData("radar: no frames")
    res = {"host": host, "frames": frames}
    _radar_cache.update(at=now, data=res)
    return res


def radar_tiles(view, z=RADAR_ZOOM):
    """Tiles (z/x/y) covering the view and where they sit in view pixels."""
    s, w, n, e = view.bounds(0.02)
    nt = 2 ** z

    def tx(lon):
        return int((lon + 180) / 360 * nt)

    def ty(lat):
        la = math.radians(max(-85, min(85, lat)))
        return int((1 - math.log(math.tan(la) + 1 / math.cos(la)) / math.pi) / 2 * nt)

    def lon_of(x):
        return x / nt * 360 - 180

    def lat_of(y):
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / nt))))
    out = []
    for x in range(tx(w), tx(e) + 1):
        for y in range(ty(n), ty(s) + 1):
            x0, y0 = view.xy(lat_of(y), lon_of(x))
            x1, y1 = view.xy(lat_of(y + 1), lon_of(x + 1))
            out.append({"z": z, "x": x % nt, "y": y, "px": round(x0, 1), "py": round(y0, 1),
                        "pw": round(x1 - x0, 1), "ph": round(y1 - y0, 1)})
    return out
