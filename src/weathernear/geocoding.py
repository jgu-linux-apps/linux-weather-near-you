"""Place names.

search(): Open-Meteo geocoding (GeoNames data) — the user types a name, we get coordinates.
reverse(): Nominatim (OpenStreetMap) — a name for coordinates, ONLY when the user turned it on.
Names are for display only; the forecast is always requested for the coordinates.
"""
import threading
import time

from . import http

SEARCH_URL = "https://geocoding-api.open-meteo.com/v1/search"
REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"
SEARCH_ATTRIBUTION = "Location data based on GeoNames (CC BY 4.0)"
REVERSE_ATTRIBUTION = "© OpenStreetMap contributors (ODbL), Nominatim"


def search(name, lang="pl", count=8, get_json=http.get_json):
    name = (name or "").strip()
    if len(name) < 2:
        return []
    resp = get_json(SEARCH_URL, {"name": name, "count": count, "language": lang, "format": "json"})
    data = resp.data
    if not isinstance(data, dict):
        raise http.InvalidData("geocoding payload is not an object")
    out = []
    for r in data.get("results") or []:
        try:
            lat, lon = float(r["latitude"]), float(r["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        detail = ", ".join(x for x in (r.get("admin1"), r.get("country")) if x)
        out.append({"name": str(r.get("name") or ""), "detail": detail, "lat": lat, "lon": lon,
                    "elevation": r.get("elevation"), "timezone": r.get("timezone") or ""})
    return out


_last_reverse = [0.0]
_reverse_lock = threading.Lock()


def round_for_privacy(lat, lon):
    """3 decimals ≈ 110 m north-south: enough for a district/village name, not a street address."""
    return round(lat, 3), round(lon, 3)


def reverse(lat, lon, lang="pl", get_json=http.get_json):
    """Nominatim reverse geocoding at zoom 14 (suburb/village). Max 1 request per second (policy)."""
    lat, lon = round_for_privacy(lat, lon)
    with _reverse_lock:
        wait = 1.1 - (time.monotonic() - _last_reverse[0])
        if wait > 0:
            time.sleep(wait)
        _last_reverse[0] = time.monotonic()
    resp = get_json(REVERSE_URL, {"format": "jsonv2", "lat": f"{lat:.3f}", "lon": f"{lon:.3f}", "zoom": 14,
                                  "addressdetails": 1, "accept-language": lang})
    data = resp.data
    if not isinstance(data, dict) or data.get("error"):
        return None
    a = data.get("address") or {}
    local = (a.get("suburb") or a.get("city_district") or a.get("quarter") or a.get("neighbourhood")
             or a.get("village") or a.get("hamlet"))
    town = a.get("city") or a.get("town") or a.get("municipality") or a.get("village")
    parts = [p for p in (town, local) if p]
    if len(parts) == 2 and parts[0] == parts[1]:
        parts = parts[:1]
    return "–".join(parts) if parts else (data.get("name") or None)
