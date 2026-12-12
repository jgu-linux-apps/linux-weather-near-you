"""The Moon, computed locally (no network, the location never leaves the machine).

- phase events (new moon, quarters, full moon): Meeus, Astronomical Algorithms, ch. 49
  (accurate to well under a minute);
- illuminated fraction: Meeus ch. 48 with the ch. 47 fundamental arguments;
- position for rise/set: the Astronomical Almanac's low-precision series (~0.3°, i.e. rise and
  set times within a couple of minutes), searched by scanning the altitude.
Times are unix seconds (UT); a fixed ΔT of 69 s converts the dynamical time of the series.
"""
import math

SYNODIC = 29.530588861
DELTA_T = 69.0               # s, TT − UT around 2025–2030
FRAMES = 30                  # phase images icons/moon/moon-00.png … moon-29.png (00 = new moon)
NEW, FIRST, FULL, LAST = 0.0, 0.25, 0.5, 0.75

_r = math.radians


def _sin(d):
    return math.sin(_r(d))


def _cos(d):
    return math.cos(_r(d))


def jd(ts):
    return ts / 86400.0 + 2440587.5


def unix(jd_):
    return (jd_ - 2440587.5) * 86400.0


# ------------------------------------------------------------------ phase events (Meeus ch. 49)

_PLANETARY = [
    (299.77, 0.107408, 325), (251.88, 0.016321, 165), (251.83, 26.651886, 164), (349.42, 36.412478, 126),
    (84.66, 18.206239, 110), (141.74, 53.303771, 62), (207.14, 2.453732, 60), (154.84, 7.306860, 56),
    (34.52, 27.261239, 47), (207.19, 0.121824, 42), (291.34, 1.844379, 40), (161.72, 24.198154, 37),
    (239.56, 25.513099, 35), (331.55, 3.592518, 23),
]


def phase_jde(k):
    """JDE of the lunation k (integer = new moon, +.25 first quarter, +.5 full, +.75 last quarter)."""
    T = k / 1236.85
    jde = (2451550.09766 + 29.530588861 * k + 0.00015437 * T ** 2 - 0.000000150 * T ** 3
           + 0.00000000073 * T ** 4)
    E = 1 - 0.002516 * T - 0.0000074 * T ** 2
    M = 2.5534 + 29.10535670 * k - 0.0000014 * T ** 2 - 0.00000011 * T ** 3
    Mp = (201.5643 + 385.81693528 * k + 0.0107582 * T ** 2 + 0.00001238 * T ** 3
          - 0.000000058 * T ** 4)
    F = 160.7108 + 390.67050284 * k - 0.0016118 * T ** 2 - 0.00000227 * T ** 3 + 0.000000011 * T ** 4
    Om = 124.7746 - 1.56375588 * k + 0.0020672 * T ** 2 + 0.00000215 * T ** 3
    frac = round((k - math.floor(k)) * 4) % 4
    s = _sin
    if frac in (0, 2):
        new = frac == 0
        c = ((-0.40720 if new else -0.40614) * s(Mp) + (0.17241 if new else 0.17302) * E * s(M)
             + (0.01608 if new else 0.01614) * s(2 * Mp) + (0.01039 if new else 0.01043) * s(2 * F)
             + (0.00739 if new else 0.00734) * E * s(Mp - M) - (0.00514 if new else 0.00515) * E * s(Mp + M)
             + (0.00208 if new else 0.00209) * E * E * s(2 * M) - 0.00111 * s(Mp - 2 * F)
             - 0.00057 * s(Mp + 2 * F) + 0.00056 * E * s(2 * Mp + M) - 0.00042 * s(3 * Mp)
             + 0.00042 * E * s(M + 2 * F) + 0.00038 * E * s(M - 2 * F) - 0.00024 * E * s(2 * Mp - M)
             - 0.00017 * s(Om) - 0.00007 * s(Mp + 2 * M) + 0.00004 * s(2 * Mp - 2 * F)
             + 0.00004 * s(3 * M) + 0.00003 * s(Mp + M - 2 * F) + 0.00003 * s(2 * Mp + 2 * F)
             - 0.00003 * s(Mp + M + 2 * F) + 0.00003 * s(Mp - M + 2 * F) - 0.00002 * s(Mp - M - 2 * F)
             - 0.00002 * s(3 * Mp + M) + 0.00002 * s(4 * Mp))
    else:
        c = (-0.62801 * s(Mp) + 0.17172 * E * s(M) - 0.01183 * E * s(Mp + M) + 0.00862 * s(2 * Mp)
             + 0.00804 * s(2 * F) + 0.00454 * E * s(Mp - M) + 0.00204 * E * E * s(2 * M)
             - 0.00180 * s(Mp - 2 * F) - 0.00070 * s(Mp + 2 * F) - 0.00040 * s(3 * Mp)
             - 0.00034 * E * s(2 * Mp - M) + 0.00032 * E * s(M + 2 * F) + 0.00032 * E * s(M - 2 * F)
             - 0.00028 * E * E * s(Mp + 2 * M) + 0.00027 * E * s(2 * Mp + M) - 0.00017 * s(Om)
             - 0.00005 * s(Mp - M - 2 * F) + 0.00004 * s(2 * Mp + 2 * F) - 0.00004 * s(Mp + M + 2 * F)
             + 0.00004 * s(Mp - 2 * M) + 0.00003 * s(Mp + M - 2 * F) + 0.00003 * s(3 * M)
             + 0.00002 * s(2 * Mp - 2 * F) + 0.00002 * s(Mp - M + 2 * F) - 0.00002 * s(3 * Mp + M))
        W = (0.00306 - 0.00038 * E * _cos(M) + 0.00026 * _cos(Mp) - 0.00002 * _cos(Mp - M)
             + 0.00002 * _cos(Mp + M) + 0.00002 * _cos(2 * F))
        c += W if frac == 1 else -W
    A1 = 299.77 + 0.107408 * k - 0.009173 * T ** 2
    planetary = sum(coef * 1e-6 * s(A1 if i == 0 else a0 + a1 * k)
                    for i, (a0, a1, coef) in enumerate(_PLANETARY))
    return jde + c + planetary


def phase_time(k):
    """Unix time (UT) of the lunation event k."""
    return unix(phase_jde(k)) - DELTA_T


def _k_near(ts):
    return (jd(ts) - 2451550.09766) / SYNODIC


def events(start, end, kinds=(NEW, FIRST, FULL, LAST)):
    """[(time, kind)] of the phase events between start and end (unix), in order."""
    out = []
    k0 = math.floor(_k_near(start)) - 1
    for k in range(k0, k0 + int((end - start) / 86400 / SYNODIC) + 3):
        for q in kinds:
            t = phase_time(k + q)
            if start <= t < end:
                out.append((t, q))
    return sorted(out)


def lunation(ts):
    """(previous new moon, next new moon) around ts."""
    k = math.floor(_k_near(ts))
    a, b = phase_time(k), phase_time(k + 1)
    while a > ts:
        k -= 1
        a, b = phase_time(k), a
    while b <= ts:
        k += 1
        a, b = b, phase_time(k + 1)
    return a, b


def age_fraction(ts):
    """0 at new moon → 0.5 at full moon → 1 at the next new moon (true, not mean, lunation)."""
    a, b = lunation(ts)
    # each half of the cycle is scaled on its own so the full moon lands exactly on 0.5
    full = phase_time(round(_k_near(a)) + 0.5)
    if ts < full:
        return 0.5 * (ts - a) / (full - a)
    return 0.5 + 0.5 * (ts - full) / (b - full)


def frame(ts):
    """Index of the phase image for ts (0 … FRAMES-1)."""
    return int(round(age_fraction(ts) * FRAMES)) % FRAMES


# ------------------------------------------------------------------ position (low precision)

def _fundamental(T):
    D = 297.8501921 + 445267.1114034 * T - 0.0018819 * T * T
    M = 357.5291092 + 35999.0502909 * T - 0.0001536 * T * T
    Mp = 134.9633964 + 477198.8675055 * T + 0.0087414 * T * T
    return D, M, Mp


def illumination(ts):
    """Illuminated fraction of the disk, 0 … 1 (Meeus 48.4 with the phase angle series)."""
    T = (jd(ts + DELTA_T) - 2451545.0) / 36525
    D, M, Mp = _fundamental(T)
    i = (180 - D - 6.289 * _sin(Mp) + 2.100 * _sin(M) - 1.274 * _sin(2 * D - Mp) - 0.658 * _sin(2 * D)
         - 0.214 * _sin(2 * Mp) - 0.110 * _sin(D))
    return (1 + _cos(i)) / 2


def ecliptic(ts):
    """(longitude °, latitude °, horizontal parallax °), geocentric, of date."""
    T = (jd(ts + DELTA_T) - 2451545.0) / 36525
    lam = (218.32 + 481267.881 * T + 6.29 * _sin(135.0 + 477198.87 * T) - 1.27 * _sin(259.3 - 413335.36 * T)
           + 0.66 * _sin(235.7 + 890534.22 * T) + 0.21 * _sin(269.9 + 954397.74 * T)
           - 0.19 * _sin(357.5 + 35999.05 * T) - 0.11 * _sin(186.5 + 966404.03 * T))
    beta = (5.13 * _sin(93.3 + 483202.02 * T) + 0.28 * _sin(228.2 + 960400.89 * T)
            - 0.28 * _sin(318.3 + 6003.15 * T) - 0.17 * _sin(217.6 - 407332.21 * T))
    par = (0.9508 + 0.0518 * _cos(135.0 + 477198.87 * T) + 0.0095 * _cos(259.3 - 413335.36 * T)
           + 0.0078 * _cos(235.7 + 890534.22 * T) + 0.0028 * _cos(269.9 + 954397.74 * T))
    return lam % 360, beta, par


def distance_km(ts):
    """Earth–Moon distance (centre to centre) from the horizontal parallax, ± a few hundred km."""
    return 6378.14 / math.sin(math.radians(ecliptic(ts)[2]))


def equatorial(ts):
    """(right ascension °, declination °, parallax °)."""
    lam, beta, par = ecliptic(ts)
    T = (jd(ts) - 2451545.0) / 36525
    eps = 23.439291 - 0.0130042 * T
    sl, cl, sb, cb, se, ce = _sin(lam), _cos(lam), _sin(beta), _cos(beta), _sin(eps), _cos(eps)
    ra = math.degrees(math.atan2(sl * ce - (sb / cb) * se, cl)) % 360
    dec = math.degrees(math.asin(sb * ce + cb * se * sl))
    return ra, dec, par


def gmst(ts):
    d = jd(ts) - 2451545.0
    T = d / 36525
    return (280.46061837 + 360.98564736629 * d + 0.000387933 * T * T) % 360


def altitude(ts, lat, lon):
    """Geocentric altitude of the Moon's centre (°) and the altitude at which it rises/sets."""
    ra, dec, par = equatorial(ts)
    H = gmst(ts) + lon - ra
    alt = math.degrees(math.asin(_sin(lat) * _sin(dec) + _cos(lat) * _cos(dec) * _cos(H)))
    return alt, 0.7275 * par - 0.5667      # upper limb on the horizon, refraction 34′, parallax


def _above(ts, lat, lon):
    a, h0 = altitude(ts, lat, lon)
    return a - h0


def rise_set(start, end, lat, lon, step=600):
    """[(time, 'rise' | 'set')] between start and end (unix), found by scanning the altitude."""
    out = []
    t0, f0 = start, _above(start, lat, lon)
    t = start
    while t < end:
        t1 = min(t + step, end)
        f1 = _above(t1, lat, lon)
        if (f0 <= 0) != (f1 <= 0):
            a, b, fa = t0, t1, f0
            for _ in range(18):                  # 600 s / 2^18 ≪ 1 s
                m = (a + b) / 2
                fm = _above(m, lat, lon)
                if (fa <= 0) == (fm <= 0):
                    a, fa = m, fm
                else:
                    b = m
            out.append(((a + b) / 2, "rise" if f1 > 0 else "set"))
        t, t0, f0 = t1, t1, f1
    return out


def sky(now, lat, lon, day_start=None):
    """Where the Moon is on today's arc.
    Returns dict(up, rise, set, progress, gone, next_rise):
    - up: rise/set bracket now and progress is 0…1;
    - down after a pass that ended today (set ≥ day_start, the local midnight): rise/set are that
      pass, gone is True and next_rise is the coming rise, so "today in the sky" keeps today's arc
      with the Moon at its setting end instead of jumping to tomorrow's times;
    - otherwise down: rise/set are the next ones.
    progress is -1 whenever it is down. Times are None when the Moon does not rise or set within
    the search window (polar regions)."""
    ev = rise_set(now - 30 * 3600, now + 54 * 3600, lat, lon)
    up = _above(now, lat, lon) > 0
    after = [(t, k) for t, k in ev if t > now]
    next_rise = min((t for t, k in after if k == "rise"), default=None)
    if up:
        rise = max((t for t, k in ev if k == "rise" and t <= now), default=None)
        sett = min((t for t, k in after if k == "set"), default=None)
        prog = max(0.0, min(1.0, (now - rise) / (sett - rise))) if rise and sett else -1
        return {"up": True, "rise": rise, "set": sett, "progress": prog, "gone": False, "next_rise": next_rise}
    last_set = max((t for t, k in ev if k == "set" and t <= now), default=None)
    if day_start is not None and last_set is not None and last_set >= day_start:
        last_rise = max((t for t, k in ev if k == "rise" and t < last_set), default=None)
        if last_rise is not None:
            return {"up": False, "rise": last_rise, "set": last_set, "progress": -1, "gone": True,
                    "next_rise": next_rise}
    rise = next_rise
    sett = min((t for t, k in after if k == "set" and rise and t > rise), default=None)
    return {"up": False, "rise": rise, "set": sett, "progress": -1, "gone": False, "next_rise": next_rise}
