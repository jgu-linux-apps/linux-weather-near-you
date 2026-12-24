#!/usr/bin/env python3
"""Generate icons/sky/fog-*.png: soft fog for the animated backdrop and the big fog glyph (deterministic).

Fog has no outline, so shapes (rectangles, ellipses) always look wrong. These are layers of smooth
noise, stretched sideways into wisps and bent by a second noise. Only alpha varies. The left and
right edges meet (the backdrop repeats the picture to loop it), the top and bottom fade to nothing.
Needs numpy and Pillow (only to rebuild the pictures; the app does not use them)."""
import os

import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "icons", "sky")
W, H = 1024, 512
TINT = (236, 241, 250)


def noise(rng, nx, ny, u, v):
    """Smooth value noise on an nx × ny grid; u, v in 0…1, repeating in both directions."""
    g = rng.random((ny, nx))
    x, y = (u % 1) * nx, (v % 1) * ny
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - ix, y - iy
    fx, fy = (f * f * f * (f * (f * 6 - 15) + 10) for f in (fx, fy))
    x0, x1, y0, y1 = ix % nx, (ix + 1) % nx, iy % ny, (iy + 1) % ny
    return ((g[y0, x0] * (1 - fx) + g[y0, x1] * fx) * (1 - fy)
            + (g[y1, x0] * (1 - fx) + g[y1, x1] * fx) * fy)


def fbm(rng, nx, ny, u, v, octaves):
    total, amp, norm = 0, 1.0, 0
    for o in range(octaves):
        total = total + amp * noise(rng, nx << o, ny << o, u, v)
        norm += amp
        amp *= 0.42
    return total / norm


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bank(name, seed, nx, ny, octaves, lo, hi, top, bottom):
    """lo…hi: noise values that become clear air…full fog; top/bottom: height of the soft ends."""
    rng = np.random.default_rng(seed)
    v, u = np.mgrid[0:H, 0:W]
    u, v = (u + 0.5) / W, (v + 0.5) / H
    bend = fbm(rng, 3, 2, u, v, 3) - 0.5
    lift = fbm(rng, 2, 2, u, v, 3) - 0.5
    n = fbm(rng, nx, ny, u + 0.10 * bend, v + 0.28 * lift, octaves)
    a = smooth(lo, hi, n) * smooth(0, top, v) * smooth(0, bottom, 1 - v)
    a = a * 255 + rng.random(a.shape) - 0.5              # a little dither: no contour lines
    a[0] = a[-1] = 0
    px = np.empty((H, W, 4), np.uint8)
    px[..., :3] = TINT
    px[..., 3] = np.clip(np.round(a), 0, 255)
    path = os.path.join(OUT, name + ".png")
    Image.fromarray(px, "RGBA").save(path, optimize=True)
    print(name, os.path.getsize(path) // 1024, "KB")


def wisp(name, w=256, h=48, tint=(148, 163, 184)):
    """One soft streak for the big fog glyph: full in the middle, gone at every edge."""
    v, u = np.mgrid[0:h, 0:w]
    u, v = np.abs((u + 0.5) / w * 2 - 1), np.abs((v + 0.5) / h * 2 - 1)
    a = smooth(0, 0.75, 1 - u) * smooth(0, 0.8, 1 - v / (0.55 + 0.45 * np.sqrt(1 - u * u)))
    px = np.empty((h, w, 4), np.uint8)
    px[..., :3] = tint
    px[..., 3] = np.round(a * 255)
    Image.fromarray(px, "RGBA").save(os.path.join(OUT, name + ".png"), optimize=True)


if __name__ == "__main__":
    wisp("fog-wisp")
    bank("fog-far", 11, 3, 4, 3, 0.32, 0.78, 0.40, 0.40)      # thin, high wisps
    bank("fog-near", 29, 2, 3, 3, 0.24, 0.76, 0.55, 0.25)     # a thick bank lying low
