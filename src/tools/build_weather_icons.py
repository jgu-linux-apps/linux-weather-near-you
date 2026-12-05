#!/usr/bin/env python3
"""Generate icons/weather/*.svg (static weather glyphs, same shapes as the Aurora mockup)."""
import math
import os

OUT = os.path.join(os.path.dirname(__file__), "..", "icons", "weather")
DEFS = ('<defs><linearGradient id="gs" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fde68a"/>'
        '<stop offset="1" stop-color="#fb923c"/></linearGradient><linearGradient id="gc" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#cbd5e1"/></linearGradient>'
        '<linearGradient id="gd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#94a3b8"/>'
        '<stop offset="1" stop-color="#475569"/></linearGradient></defs>')


def sun(cx=24, cy=24, r=8.5):
    rays = "".join(
        f'<line x1="{cx + math.cos(a) * (r + 4.5):.2f}" y1="{cy + math.sin(a) * (r + 4.5):.2f}" '
        f'x2="{cx + math.cos(a) * (r + 8.5):.2f}" y2="{cy + math.sin(a) * (r + 8.5):.2f}"/>'
        for a in (i * math.pi / 4 for i in range(8)))
    return (f'<g stroke="#f59e0b" stroke-width="2.4" stroke-linecap="round">{rays}</g>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#gs)"/>')


def cloud(dx=0, dy=0, fill="url(#gc)"):
    return (f'<path transform="translate({dx} {dy})" d="M14 36h20a7 7 0 0 0 .6-14 10 10 0 0 0-19-2.5A7.8 7.8 0 0 0 14 36z" '
            f'fill="{fill}" stroke="#64748b" stroke-opacity=".55" stroke-width="1"/>')


MOON = '<path d="M30 10a14 14 0 1 0 8 25A12 12 0 0 1 30 10z" fill="#fde68a"/>'
ICONS = {
    "sun": sun(),
    "moon": MOON + '<circle cx="12" cy="13" r="1" fill="#fde68a"/><circle cx="40" cy="15" r=".8" fill="#fde68a"/>',
    "partly-day": f'<g transform="translate(-5 -5) scale(.85)">{sun()}</g>{cloud(4, 4)}',
    "partly-night": f'<g transform="translate(-4 -6) scale(.8)">{MOON}</g>{cloud(4, 4)}',
    "clouds": cloud(-6, -4, "url(#gd)") + cloud(2, 2),
    "rain": cloud(0, -6) + "".join(f'<line x1="{x}" y1="34" x2="{x - 2}" y2="41" stroke="#3b82f6" stroke-width="2.4" '
                                   f'stroke-linecap="round"/>' for x in (16, 23, 30)),
    "drizzle": cloud(0, -6) + "".join(f'<line x1="{x}" y1="35" x2="{x - 1}" y2="38" stroke="#60a5fa" stroke-width="2" '
                                      f'stroke-linecap="round"/>' for x in (15, 20, 25, 30)),
    "sleet": cloud(0, -6) + '<line x1="17" y1="34" x2="15" y2="40" stroke="#3b82f6" stroke-width="2.4" stroke-linecap="round"/>'
             '<circle cx="24" cy="38" r="1.9" fill="#93c5fd"/><line x1="31" y1="34" x2="29" y2="40" stroke="#3b82f6" '
             'stroke-width="2.4" stroke-linecap="round"/>',
    "snow": cloud(0, -6) + "".join(f'<circle cx="{x}" cy="{y}" r="1.9" fill="#93c5fd"/>'
                                   for x, y in ((16, 36), (24, 39), (32, 36))),
    "storm": cloud(0, -6, "url(#gd)") + '<path d="M25 31l-5 8h5l-3 7 8-10h-5l3-5z" fill="#facc15"/>',
    "fog": cloud(0, -8) + "".join(f'<line x1="{10 + i * 2}" y1="{y}" x2="{38 - i * 2}" y2="{y}" stroke="#94a3b8" '
                                  f'stroke-width="2.4" stroke-linecap="round"/>' for i, y in enumerate((32, 37, 42))),
}

# cloud-only bases for the animated icons (drops/flakes/bolt/fog lines are drawn by QML on top)
ICONS.update({
    "_base-rain": cloud(0, -6),
    "_base-storm": cloud(0, -6, "url(#gd)"),
    "_base-fog": cloud(0, -8),
})

os.makedirs(OUT, exist_ok=True)
for name, body in ICONS.items():
    with open(os.path.join(OUT, f"{name}.svg"), "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48">{DEFS}{body}</svg>\n')
print(f"{len(ICONS)} icons → {os.path.normpath(OUT)}")
