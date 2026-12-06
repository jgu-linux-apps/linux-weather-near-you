#!/usr/bin/env python3
"""Render the moon phase images used by the Moon tile (build-time tool, not run by the app).

Input: NASA's CGI Moon Kit (Scientific Visualization Studio, https://svs.gsfc.nasa.gov/4720),
public-domain LRO data kept in tools/moon-src/:
  lroc_color_poles_1k.jpg  – LROC WAC colour mosaic, equirectangular 1024 × 512
  ldem_3_8bit.jpg          – LOLA elevation, same grid, 8-bit
The near side is projected orthographically onto a disk, the relief bends the surface normals,
and the Sun lights it from the direction of the phase with a Lommel-Seeliger law (the Moon's
flat-looking full disk). Near the terminator crater walls throw shadows like on a photograph;
the night side keeps a faint bluish earthshine.

    python3 tools/gen_moon.py OUT_DIR [--size 192] [--steps 30]

writes OUT_DIR/moon-00.png … moon-NN.png, step i = age i/steps of the synodic month
(00 = new moon, steps/2 = full moon), RGBA with a transparent background. Northern-hemisphere
view (north up); the app mirrors the image for the southern hemisphere.
"""
import argparse
import math
import os

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "moon-src")
SS = 2            # supersampling
RELIEF = 0.045    # height scale (exaggerated ~4× so the relief reads at icon size)
NIGHT_LEVEL = 0.25  # brightness of the shadowed surface


def load_maps():
    col = np.asarray(Image.open(os.path.join(SRC, "lroc_color_poles_1k.jpg")).convert("RGB"), float) / 255
    dem = np.asarray(Image.open(os.path.join(SRC, "ldem_3_8bit.jpg")).convert("L"), float) / 255
    return col, dem


def project(col, dem, n):
    """Orthographic near side: per pixel (x, y, z) on the unit sphere, albedo (RGB) and height."""
    ys, xs = np.mgrid[0:n, 0:n]
    x = (xs + 0.5) / n * 2 - 1
    y = (ys + 0.5) / n * 2 - 1          # image y, down
    r2 = x * x + y * y
    z = np.sqrt(np.clip(1 - r2, 0, 1))
    lat = np.arcsin(np.clip(-y, -1, 1))
    lon = np.arctan2(x, z)
    H, W = dem.shape
    row = (0.5 - lat / math.pi) * H - 0.5
    colx = (lon / (2 * math.pi) + 0.5) * W - 0.5
    coords = [row, colx]
    alb = np.dstack([ndimage.map_coordinates(col[..., c], coords, order=1, mode="wrap") for c in range(3)])
    h = ndimage.map_coordinates(dem, coords, order=1, mode="nearest")
    return x, y, z, alb, h


def render(x, y, z, alb, h, age_frac, n):
    e = 2 * math.pi * age_frac
    L = (math.sin(e), 0.0, -math.cos(e))    # sun direction: x right, y up, z to the viewer
    # relief → normals (screen-space gradient of the projected height)
    hh = (h - 0.5) * RELIEF
    gy, gx = np.gradient(hh, 2.0 / n)
    nx, ny, nz = x - gx * z, y - gy * z, z.copy()
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
    nx, ny, nz = nx / ln, ny / ln, nz / ln
    mu0 = nx * L[0] - ny * L[1] + nz * L[2]
    mu = np.clip(nz, 1e-3, 1)
    lit = np.clip(mu0, 0, None)
    ls = lit / (lit + mu)                     # Lommel-Seeliger
    shade = 1.7 * ls + 0.12 * lit
    # soft terminator of the sphere itself (penumbra + scattering by relief)
    s0 = x * L[0] + z * L[2]
    shade *= np.clip((s0 + 0.03) / 0.06, 0, 1)
    # albedo: LROC colour is brownish; keep a hint of it, lift contrast between maria and highlands
    lum = alb @ np.array([0.30, 0.55, 0.15])
    lum = np.clip((lum - 0.06) / 0.62, 0, 1) ** 0.85
    tint = 0.85 * np.array([1.0, 0.985, 0.955]) + 0.15 * alb / (alb.mean(axis=2, keepdims=True) + 1e-6)
    day = (lum * shade)[..., None] * tint
    # the night side shows the surface too, dimmed and cool (as in phase charts): the whole disk is
    # always visible and the phase reads as a shadow lying on it
    night = (NIGHT_LEVEL * lum)[..., None] * np.array([0.86, 0.90, 1.0]) + 0.04
    lit_w = np.clip(lum * shade / 0.10, 0, 1)        # 1 on the day side, 0 deep in the night side
    rgb = lit_w[..., None] * np.maximum(day, night) + (1 - lit_w[..., None]) * night
    rgb = np.clip(rgb, 0, 1) ** (1 / 1.2)
    r = np.sqrt(x * x + y * y)
    alpha = np.clip((1 - r) * n / 2.0, 0, 1)
    return (np.dstack([np.clip(rgb, 0, 1), alpha]) * 255 + 0.5).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--size", type=int, default=192)
    ap.add_argument("--steps", type=int, default=30)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    n = a.size * SS
    x, y, z, alb, h = project(*load_maps(), n)
    for i in range(a.steps):
        arr = render(x, y, z, alb, h, i / a.steps, n)
        im = Image.fromarray(arr, "RGBA").resize((a.size, a.size), Image.LANCZOS)
        # a 256-colour palette (with alpha) is ~3× smaller and invisible on a grey Moon
        im = im.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
        im.save(os.path.join(a.out, f"moon-{i:02d}.png"), optimize=True)


if __name__ == "__main__":
    main()
