#!/usr/bin/env python3
"""Writes a widget snapshot from the offline Kraków fixture, moved to today (nested tests only).
Usage: make_snapshot.py OUT.json [place] [lang] [age_hours]"""
import copy
import json
import os
import sys
import time

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)
from weathernear import present, widget  # noqa: E402
from weathernear.providers import openmeteo  # noqa: E402

out = sys.argv[1]
place = sys.argv[2] if len(sys.argv) > 2 else "Kraków"
lang = sys.argv[3] if len(sys.argv) > 3 else "pl"
age_h = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
with open(os.path.join(SRC, "tests", "fixtures", "openmeteo_krakow.json"), encoding="utf-8") as f:
    data = json.load(f)
now = time.time()
shift = round((now - data["current"]["time"]) / 86400) * 86400   # whole days: local days stay aligned
data = copy.deepcopy(data)
for section in ("current", "hourly", "daily", "minutely_15"):
    block = data.get(section) or {}
    for key in ("time", "sunrise", "sunset"):
        if isinstance(block.get(key), list):
            block[key] = [t + shift for t in block[key]]
        elif isinstance(block.get(key), (int, float)):
            block[key] += shift
fetched = now - age_h * 3600
fc = openmeteo.parse(data, 50.0614, 19.9366, fetched_at=fetched)
view = present.present_forecast(fc, None, lang, now=fetched)
os.makedirs(os.path.dirname(out), exist_ok=True)
widget.Writer(out).update(view, place, lang)
print(out)
