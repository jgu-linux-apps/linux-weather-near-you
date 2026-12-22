#!/usr/bin/env python3
"""Make icons/weather-tray/ from icons/weather/: the same glyphs with a darker cloud outline, darker
fog lines and rain/snow drops and an outlined Moon, so they read on a light top bar (e.g. the Aurora
theme in light mode) as well as on a dark one. Run after changing icons/weather/, then bump
ICON_REV in weathernear/tray.py (the AppIndicator extension caches tray icons by name)."""
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(HERE, "icons", "weather")
DST = os.path.join(HERE, "icons", "weather-tray")
SUBS = (
    ('stroke="#64748b" stroke-opacity=".55" stroke-width="1"',
     'stroke="#334155" stroke-opacity=".9" stroke-width="2.4" stroke-linejoin="round"'),
    ('stroke="#94a3b8" stroke-width="2.4"', 'stroke="#64748b" stroke-width="3"'),
    ('fill="#93c5fd"', 'fill="#3b82f6"'),
    ('stroke="#60a5fa"', 'stroke="#2563eb"'),
    ('<path d="M30 10a14 14 0 1 0 8 25A12 12 0 0 1 30 10z" fill="#fde68a"/>',
     '<path d="M30 10a14 14 0 1 0 8 25A12 12 0 0 1 30 10z" fill="#fde68a" stroke="#a16207" '
     'stroke-width="2.2" stroke-linejoin="round"/>'),
)

os.makedirs(DST, exist_ok=True)
for name in sorted(os.listdir(SRC)):
    if not name.endswith(".svg") or name.startswith("_"):
        continue
    with open(os.path.join(SRC, name), encoding="utf-8") as f:
        svg = f.read()
    for old, new in SUBS:
        svg = svg.replace(old, new)
    with open(os.path.join(DST, name), "w", encoding="utf-8") as f:
        f.write(svg)
    print(name)
