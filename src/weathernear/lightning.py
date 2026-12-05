"""Real lightning seen from space: EUMETSAT MTG Lightning Imager (LI), via the public EUMETView WMS.

Layer `mtg_fd:li_afa` (LI Level 2 Accumulated Flash Area): how many flashes lit each 2 km pixel
of the FCI grid, one picture per 5 minutes, about 10–15 minutes behind real time. The service is
free and needs no account (WMS capabilities: Fees none, AccessConstraints none); credit "© EUMETSAT".

What leaves the computer: one small PNG request every 5 minutes for a box of about 8° × 5°
around you, whose centre is rounded to 0.25° (about 25 km), so the exact point never leaves.

The picture is turned into strike cells (lat, lon, time, intensity 1…20) by reading its pixels:
transparent = nothing, colour from pale yellow (1 flash / 5 min) to dark red (20+).
"""
import math
import re
import threading
import time
from datetime import datetime, timezone

from . import http
from .geo import distance_km

WMS_URL = "https://view.eumetsat.int/geoserver/ows"
CAPS_URL = "https://view.eumetsat.int/geoserver/mtg_fd/li_afa/ows"     # layer-scoped: ~7 kB
LAYER = "mtg_fd:li_afa"
STEP = 300                  # s between pictures
FRAMES = 6                  # 30 minutes of pictures
CAPS_TTL = 240              # s
HALF_LAT, HALF_LON = 2.5, 4.0            # the box around you (degrees)
PX_LAT, PX_LON = 400, 640                # picture size: about 1.4 km × 0.8 km per pixel here
ROUND = 0.25                # the box centre is rounded to this (degrees)
CELL_LAT, CELL_LON = 0.03, 0.05          # strike cells shown on the map (~3 km)
NEAR_KM = 100               # "near you" for the Storms summary
ALERT_KM = 30               # notification / banner / storm sky
ALERT_FRESH = 2 * STEP      # only the newest two pictures count for "now"
MAX_CELLS = 600

COMPASS8 = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def area(lat, lon):
    """(south, west, north, east) of the box around a point, centre rounded (privacy + cache)."""
    clat = round(lat / ROUND) * ROUND
    clon = round(lon / ROUND) * ROUND
    return (round(clat - HALF_LAT, 4), round(clon - HALF_LON, 4), round(clat + HALF_LAT, 4), round(clon + HALF_LON, 4))


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_latest(xml):
    """Unix time of the newest picture from the WMS capabilities (the time dimension's default)."""
    m = re.search(r'<Dimension[^>]*name="time"[^>]*default="([^"]+)"', xml)
    if not m:
        m = re.search(r'<Dimension[^>]*name="time"[^>]*>[^<]*/([0-9T:\-.]+Z)/PT', xml)
    if not m:
        raise http.InvalidData("lightning: no time dimension")
    s = m.group(1).replace(".000Z", "Z")
    try:
        return int(datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    except ValueError:
        raise http.InvalidData("lightning: bad time " + s) from None


def level_of(r, g, b):
    """Flashes per 5 minutes from the legend colour (pale yellow 1 … dark red 20+), rough."""
    return max(1, min(20, round(1 + 19 * (1 - g / 255) ** 1.4)))


def cells_from_image(img, box, ts):
    """Strike cells from one decoded picture (QImage, ARGB32): [(lat, lon, ts, level)].
    Pixels are merged into ~3 km cells, keeping the strongest level."""
    s, w, n, e = box
    W, H = img.width(), img.height()
    if W <= 0 or H <= 0:
        return []
    cells = {}
    for y in range(H):
        lat = n - (y + 0.5) / H * (n - s)
        for x in range(W):
            c = img.pixel(x, y)
            if (c >> 24) & 0xFF < 40:
                continue
            lon = w + (x + 0.5) / W * (e - w)
            key = (math.floor(lat / CELL_LAT), math.floor(lon / CELL_LON))
            lv = level_of((c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF)
            old = cells.get(key)
            if old is None or lv > old:
                cells[key] = lv
    return [((ky + 0.5) * CELL_LAT, (kx + 0.5) * CELL_LON, ts, lv) for (ky, kx), lv in cells.items()]


def decode_png(data):
    from PySide6.QtGui import QImage
    img = QImage.fromData(data, "PNG")
    if img.isNull():
        raise http.InvalidData("lightning: picture is not a PNG")
    return img.convertToFormat(QImage.Format.Format_ARGB32)


def bearing8(lat0, lon0, lat, lon):
    brg = (math.degrees(math.atan2((lon - lon0) * math.cos(math.radians(lat0)), lat - lat0)) + 360) % 360
    return COMPASS8[int(brg / 45 + 0.5) % 8]


def summarize(cells, lat0, lon0, latest):
    """Nearest strike, counts and the 'storm now' flag for the place (lat0, lon0)."""
    nearest = None
    near_n = 0
    fresh_near = None
    for lat, lon, ts, lv in cells:
        d = distance_km(lat0, lon0, lat, lon)
        if d <= NEAR_KM:
            near_n += 1
        if nearest is None or d < nearest["km"]:
            nearest = {"km": d, "dir": bearing8(lat0, lon0, lat, lon), "time": ts, "level": lv}
        if latest and ts >= latest - ALERT_FRESH + 1 and d <= ALERT_KM and (fresh_near is None or d < fresh_near["km"]):
            fresh_near = {"km": d, "dir": bearing8(lat0, lon0, lat, lon), "time": ts, "level": lv}
    for x in (nearest, fresh_near):
        if x:
            x["km"] = round(x["km"])
    return {"nearest": nearest if nearest and nearest["km"] <= NEAR_KM else None, "count": near_n,
            "alert": fresh_near, "latest": latest}


class Monitor:
    """Keeps the last 30 minutes of pictures for one box; thread-safe, called from a worker."""

    def __init__(self, get_bytes=http.get_bytes):
        self.get_bytes = get_bytes
        self._lock = threading.Lock()
        self._caps = (0, None)          # (fetched at, latest picture time)
        self._frames = {}               # (box, ts) → cells

    def latest(self, now=None):
        now = now or time.time()
        at, latest = self._caps
        if latest is None or now - at > CAPS_TTL:
            res = self.get_bytes(CAPS_URL, {"service": "WMS", "request": "GetCapabilities", "version": "1.3.0"},
                                 accept="text/xml")
            latest = parse_latest((res.data or b"").decode("utf-8", "replace"))
            self._caps = (now, latest)
        return latest

    def frame(self, box, ts):
        key = (box, ts)
        with self._lock:
            if key in self._frames:
                return self._frames[key]
        s, w, n, e = box
        res = self.get_bytes(WMS_URL, {
            "service": "WMS", "version": "1.3.0", "request": "GetMap", "layers": LAYER, "styles": "",
            "crs": "EPSG:4326", "bbox": f"{s},{w},{n},{e}",        # WMS 1.3.0 + EPSG:4326: lat first
            "width": PX_LON, "height": PX_LAT, "format": "image/png", "transparent": "true", "time": _iso(ts)},
            accept="image/png")
        if not (res.data or b"").startswith(b"\x89PNG"):
            raise http.InvalidData("lightning: the service did not send a picture")
        cells = cells_from_image(decode_png(res.data), box, ts)
        with self._lock:
            self._frames[key] = cells
            for k in [k for k in self._frames if k[0] != box or k[1] < ts - (FRAMES + 2) * STEP]:
                del self._frames[k]
        return cells

    def update(self, lat, lon, now=None):
        """All strike cells of the last 30 minutes around (lat, lon) + summary. Raises HttpError."""
        box = area(lat, lon)
        latest = self.latest(now)
        cells = []
        for i in range(FRAMES):
            cells.extend(self.frame(box, latest - i * STEP))
        # one cell per place, the newest picture wins (age decides the colour on the map)
        merged = {}
        for c in sorted(cells, key=lambda c: c[2]):
            merged[(math.floor(c[0] / CELL_LAT), math.floor(c[1] / CELL_LON))] = c
        cells = sorted(merged.values(), key=lambda c: -c[2])[:MAX_CELLS]
        return {"box": box, "cells": cells, **summarize(cells, lat, lon, latest)}
