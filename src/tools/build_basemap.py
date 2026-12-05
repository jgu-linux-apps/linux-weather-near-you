#!/usr/bin/env python3
"""Build data/basemap.json.gz from Natural Earth 10m GeoJSON (public domain, naturalearthdata.com).

    python3 -I tools/build_basemap.py ~/.cache/wny-build/ne

Land and lakes (filled), coastline and country borders (lines), simplified to ~1 km and cut into
2° × 2° cells, so the app only reads the few cells around the place it shows. Coordinates are
stored as integers in 1/1000 degree.
"""
import gzip
import json
import math
import os
import sys

CELL = 2                     # degrees
COARSE = 20                  # first clipping level (keeps clipping of continents fast)
TOL = 0.008                  # simplification tolerance, degrees (~0.9 km)
OVERLAP = 0.01               # degrees each filled piece reaches into the next cell
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "basemap.json.gz")


def simplify(pts, tol=TOL):
    """Douglas–Peucker, iterative. A closed ring is split at its farthest point first: measured
    against a zero-length first→last segment every point would look like "on the line"."""
    if len(pts) < 3:
        return pts
    if pts[0] == pts[-1] and len(pts) > 4:
        x0, y0 = pts[0]
        far = max(range(len(pts)), key=lambda i: (pts[i][0] - x0) ** 2 + (pts[i][1] - y0) ** 2)
        return simplify(pts[:far + 1], tol)[:-1] + simplify(pts[far:], tol)
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = pts[a]
        bx, by = pts[b]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy) or 1e-12
        best, idx = -1.0, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            d = abs(dy * px - dx * py + bx * ay - by * ax) / norm
            if d > best:
                best, idx = d, i
        if best > tol:
            keep[idx] = True
            stack.append((a, idx))
            stack.append((idx, b))
    return [p for p, k in zip(pts, keep) if k]


def clip(poly, x0, y0, x1, y1):
    """Sutherland–Hodgman polygon clipping to an axis-aligned box."""
    def run(pts, inside, cross):
        out = []
        if not pts:
            return out
        prev = pts[-1]
        for cur in pts:
            if inside(cur):
                if not inside(prev):
                    out.append(cross(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(cross(prev, cur))
            prev = cur
        return out

    def at_x(x):
        return lambda p, q: (x, p[1] + (q[1] - p[1]) * (x - p[0]) / ((q[0] - p[0]) or 1e-12))

    def at_y(y):
        return lambda p, q: (p[0] + (q[0] - p[0]) * (y - p[1]) / ((q[1] - p[1]) or 1e-12), y)
    pts = run(poly, lambda p: p[0] >= x0, at_x(x0))
    pts = run(pts, lambda p: p[0] <= x1, at_x(x1))
    pts = run(pts, lambda p: p[1] >= y0, at_y(y0))
    pts = run(pts, lambda p: p[1] <= y1, at_y(y1))
    return pts


def bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def cells_of(b, size):
    for cx in range(math.floor(b[0] / size), math.floor(b[2] / size) + 1):
        for cy in range(math.floor(b[1] / size), math.floor(b[3] / size) + 1):
            yield cx, cy


def enc(pts):
    out = []
    for x, y in pts:
        out += [round(x * 1000), round(y * 1000)]
    return out


def rings(geom):
    if geom["type"] == "Polygon":
        return geom["coordinates"]
    if geom["type"] == "MultiPolygon":
        return [r for poly in geom["coordinates"] for r in poly]
    return []


def lines(geom):
    if geom["type"] == "LineString":
        return [geom["coordinates"]]
    if geom["type"] == "MultiLineString":
        return geom["coordinates"]
    return []


def main(src):
    cells = {}

    def put(cx, cy, layer, pts):
        cells.setdefault(f"{cx}_{cy}", {}).setdefault(layer, []).append(enc(pts))

    def add_polygons(fname, layer, keep=lambda props: True):
        with open(os.path.join(src, fname), encoding="utf-8") as f:
            data = json.load(f)
        for ft in data["features"]:
            if not keep(ft.get("properties") or {}):
                continue
            for ring in rings(ft["geometry"]):
                ring = simplify([tuple(p[:2]) for p in ring])
                if len(ring) < 4:
                    continue
                b = bbox(ring)
                if (b[2] - b[0]) * (b[3] - b[1]) < TOL * TOL * 4:
                    continue                       # specks smaller than the simplification
                for kx, ky in cells_of(b, COARSE):
                    coarse = clip(ring, kx * COARSE - OVERLAP, ky * COARSE - OVERLAP,
                                  (kx + 1) * COARSE + OVERLAP, (ky + 1) * COARSE + OVERLAP)
                    if len(coarse) < 3:
                        continue
                    for cx, cy in cells_of(bbox(coarse), CELL):
                        # a small overlap with the neighbouring cells hides anti-aliasing seams
                        piece = clip(coarse, cx * CELL - OVERLAP, cy * CELL - OVERLAP,
                                     (cx + 1) * CELL + OVERLAP, (cy + 1) * CELL + OVERLAP)
                        if len(piece) >= 3:
                            put(cx, cy, layer, piece)

    def add_lines(fname, layer):
        with open(os.path.join(src, fname), encoding="utf-8") as f:
            data = json.load(f)
        for ft in data["features"]:
            for line in lines(ft["geometry"]):
                line = simplify([tuple(p[:2]) for p in line])
                run, key = [], None
                for i in range(len(line) - 1):
                    a, b = line[i], line[i + 1]
                    k = (math.floor((a[0] + b[0]) / 2 / CELL), math.floor((a[1] + b[1]) / 2 / CELL))
                    if k != key:
                        if len(run) >= 2:
                            put(*key, layer, run)
                        run, key = [a], k
                    run.append(b)
                if len(run) >= 2:
                    put(*key, layer, run)

    add_polygons("ne_10m_land.geojson", "land")
    add_polygons("ne_10m_lakes.geojson", "lake", keep=lambda p: (p.get("scalerank") or 0) <= 9)
    add_lines("ne_10m_coastline.geojson", "coast")
    add_lines("ne_10m_admin_0_boundary_lines_land.geojson", "border")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8", compresslevel=9) as g:
        json.dump({"cell": CELL, "scale": 1000,
                   "source": "Natural Earth 10m (public domain), https://www.naturalearthdata.com/",
                   "cells": cells}, g, separators=(",", ":"))
    pts = sum(len(r) // 2 for c in cells.values() for layer in c.values() for r in layer)
    print(f"{len(cells)} cells, {pts} points → {os.path.normpath(OUT)} ({os.path.getsize(OUT) // 1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1])
