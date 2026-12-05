"""Coordinate helpers."""
import math
import re


def distance_km(lat1, lon1, lat2, lon2):
    """Great-circle distance (haversine), km."""
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def valid(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return False
    return math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180


def parse_coords(text):
    """'50.0614, 19.9366' / '50,0614 19,9366' / '50.06N 19.94E' → (lat, lon) or None."""
    if not text:
        return None
    t = text.strip().upper().replace("°", "").replace(";", " ")
    t = re.sub(r",\s+", " ", t)          # "50.06, 19.94": comma + space separates the numbers
    t = re.sub(r"\s+([NSEW])\b", r"\1", t)  # "50.06 N 19.94 E" → "50.06N 19.94E"
    parts = t.split()
    if len(parts) == 1 and parts[0].count(",") == 1:
        parts = parts[0].split(",")      # "50.06,19.94"; inside a number a comma is a decimal comma
    if len(parts) != 2:
        return None
    vals = []
    for part, (pos, neg) in zip(parts, (("N", "S"), ("E", "W"))):
        part = part.strip()
        sign = 1
        if part.endswith(pos):
            part = part[:-1]
        elif part.endswith(neg):
            part, sign = part[:-1], -1
        try:
            vals.append(sign * float(part.replace(",", ".")))
        except ValueError:
            return None
    lat, lon = vals
    return (lat, lon) if valid(lat, lon) else None


def fmt_coords(lat, lon, lang="pl", digits=4):
    ns = "N" if lat >= 0 else "S"
    ew = "E" if lon >= 0 else "W"
    a, b = f"{abs(lat):.{digits}f}", f"{abs(lon):.{digits}f}"
    if lang == "pl":
        a, b = a.replace(".", ","), b.replace(".", ",")
    return f"{a}° {ns}, {b}° {ew}"
