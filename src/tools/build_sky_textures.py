#!/usr/bin/env python3
"""Generate icons/sky/*.svg: tileable textures for the animated backdrop (deterministic)."""
import os
import random

OUT = os.path.join(os.path.dirname(__file__), "..", "icons", "sky")
os.makedirs(OUT, exist_ok=True)


def write(name, size, body):
    with open(os.path.join(OUT, name), "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">{body}</svg>\n')


def tiled(size, x, y, draw):
    """draw at (x, y) and at the wrapped copies so the tile has no seams"""
    out = []
    for dx in (-size, 0, size):
        for dy in (-size, 0, size):
            out.append(draw(x + dx, y + dy))
    return "".join(out)


rnd = random.Random(7)
S = 192
body = ""
for _ in range(24):                       # rain streaks: short and thin, slanted by the QML layer
    x, y, ln = rnd.uniform(0, S), rnd.uniform(0, S), rnd.uniform(6, 12)
    a = rnd.uniform(0.3, 0.6)
    body += tiled(S, x, y, lambda X, Y: f'<line x1="{X:.1f}" y1="{Y:.1f}" x2="{X:.1f}" y2="{Y + ln:.1f}" stroke="white" '
                                        f'stroke-opacity="{a:.2f}" stroke-width="0.9" stroke-linecap="round"/>')
write("rain.svg", S, body)

for name, count, rmin, rmax in (("snow-near", 12, 1.3, 2.1), ("snow-far", 24, 0.6, 1.1)):
    flakes = [(rnd.uniform(0, S), rnd.uniform(0, S), rnd.uniform(rmin, rmax), rnd.uniform(0.6, 0.95)) for _ in range(count)]
    # white flakes for the dark theme, blue-grey ones (white rim) for the light sky where white would vanish
    for suffix, fill, stroke in (("", "white", ""), ("-light", "#8ea3c4", ' stroke="white" stroke-opacity=".8" stroke-width=".6"')):
        body = "".join(tiled(S, x, y, lambda X, Y: f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{r:.2f}" fill="{fill}" '
                                                   f'fill-opacity="{a:.2f}"{stroke}/>') for x, y, r, a in flakes)
        write(f"{name}{suffix}.svg", S, body)

S2 = 256
for name, count in (("stars-a.svg", 9), ("stars-b.svg", 7)):    # sparse: text stays readable over them
    body = ""
    for _ in range(count):
        x, y, r = rnd.uniform(0, S2), rnd.uniform(0, S2), rnd.choice((0.5, 0.7, 0.7, 0.9, 1.1))
        a = rnd.uniform(0.4, 0.85)
        body += tiled(S2, x, y, lambda X, Y: f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{r}" fill="white" fill-opacity="{a:.2f}"/>')
    write(name, S2, body)
# ---- soft shapes, rasterised once by QtSvg (smooth on every GPU; vector radial gradients in
# QtQuick.Shapes showed hard blocks on NVIDIA/OpenGL)
GLOWS = {"cyan": "#22d3ee", "violet": "#a855f7", "sun": "#ffd47a", "green": "#2ee59d", "moon": "#fff6dc", "warm": "#fb923c"}
for name, col in GLOWS.items():
    write(f"glow-{name}.svg", 256,
          f'<defs><radialGradient id="g"><stop offset="0" stop-color="{col}" stop-opacity="1"/>'
          f'<stop offset=".35" stop-color="{col}" stop-opacity=".55"/><stop offset=".7" stop-color="{col}" stop-opacity=".16"/>'
          f'<stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient></defs>'
          f'<circle cx="128" cy="128" r="128" fill="url(#g)"/>')

# puffs (x, y, r) in px on a 512 × 256 canvas, each circle fully inside so nothing gets cut
PUFFS = [(150, 150, 95), (255, 118, 108), (375, 150, 92), (255, 168, 86), (95, 175, 68), (430, 180, 62)]
for name, col in (("white", "#ffffff"), ("grey", "#dfe4ee"), ("dark", "#4a5068")):
    W, H = 512, 256
    for (px, py, pr) in PUFFS:
        assert pr <= px <= W - pr and pr <= py <= H - pr, (px, py, pr)
    body = "".join(
        f'<radialGradient id="p{i}" cx="{px}" cy="{py}" r="{pr}" gradientUnits="userSpaceOnUse">'
        f'<stop offset="0" stop-color="{col}" stop-opacity=".9"/><stop offset=".55" stop-color="{col}" stop-opacity=".45"/>'
        f'<stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>' for i, (px, py, pr) in enumerate(PUFFS))
    shapes = "".join(f'<circle cx="{px}" cy="{py}" r="{pr}" fill="url(#p{i})"/>' for i, (px, py, pr) in enumerate(PUFFS))
    with open(os.path.join(OUT, f"cloud-{name}.svg"), "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><defs>{body}</defs>{shapes}</svg>\n')

R = 256
wedges = ""
import math
for i in range(14):
    a, w = i / 14 * 2 * math.pi, 0.07
    wedges += (f"M{R} {R} L{R + math.cos(a - w) * R:.1f} {R + math.sin(a - w) * R:.1f} "
               f"L{R + math.cos(a + w) * R:.1f} {R + math.sin(a + w) * R:.1f} Z ")
write("rays.svg", 2 * R, f'<defs><radialGradient id="r"><stop offset=".05" stop-color="white" stop-opacity=".45"/>'
      f'<stop offset="1" stop-color="white" stop-opacity="0"/></radialGradient></defs><path d="{wedges}" fill="url(#r)"/>')

print("sky textures →", os.path.normpath(OUT), sorted(os.listdir(OUT)))
