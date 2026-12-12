"""Core tests (no Qt needed): python3 -m unittest discover -s tests"""
import copy
import http.server
import json
import os
import re
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from weathernear import http as whttp  # noqa: E402
from weathernear import present, strings, weathercodes  # noqa: E402
from weathernear.cache import ForecastCache  # noqa: E402
from weathernear.config import Settings  # noqa: E402
from weathernear.geo import distance_km, fmt_coords, parse_coords  # noqa: E402
from weathernear.location import Location, quality  # noqa: E402
from weathernear.providers import openmeteo  # noqa: E402

with open(os.path.join(HERE, "fixtures", "openmeteo_krakow.json"), encoding="utf-8") as _f:
    FIXTURE = json.load(_f)
LAT, LON = 50.0614, 19.9366
FETCHED = FIXTURE["current"]["time"]        # 2026-12-05 13:30 Europe/Warsaw


def fc_from(data=None, fetched=FETCHED):
    return openmeteo.parse(copy.deepcopy(data or FIXTURE), LAT, LON, fetched_at=fetched)


class OpenMeteoParse(unittest.TestCase):
    def test_fixture(self):
        fc = fc_from()
        self.assertEqual(fc.provider, "open-meteo")
        self.assertEqual(len(fc.hourly), 14 * 24)
        self.assertEqual(len(fc.daily), 14)
        self.assertEqual(len(fc.quarters), 16)
        self.assertEqual(fc.timezone, "Europe/Warsaw")
        self.assertEqual(fc.utc_offset, 3600)
        self.assertAlmostEqual(fc.current.temperature, FIXTURE["current"]["temperature_2m"])
        self.assertIs(fc.current.is_day, True)
        self.assertIsInstance(fc.current.weather_code, int)
        self.assertNotEqual((fc.grid_lat, fc.grid_lon), (LAT, LON))   # model point differs from ours

    def test_missing_values_stay_none(self):
        d = copy.deepcopy(FIXTURE)
        d["hourly"]["temperature_2m"][5] = None
        del d["current"]["uv_index"]
        fc = fc_from(d)
        self.assertIsNone(fc.hourly[5].temperature)
        self.assertIsNone(fc.current.uv_index)

    def test_length_mismatch_is_invalid(self):
        d = copy.deepcopy(FIXTURE)
        d["hourly"]["temperature_2m"] = d["hourly"]["temperature_2m"][:-1]
        with self.assertRaises(whttp.InvalidData):
            fc_from(d)

    def test_non_numeric_is_invalid(self):
        d = copy.deepcopy(FIXTURE)
        d["current"]["temperature_2m"] = "warm"
        with self.assertRaises(whttp.InvalidData):
            fc_from(d)

    def test_error_payload(self):
        with self.assertRaises(whttp.ApiError):
            openmeteo.parse({"error": True, "reason": "Latitude must be in range"}, 0, 0)

    def test_empty_payload(self):
        with self.assertRaises(whttp.InvalidData):
            openmeteo.parse({"latitude": 1, "longitude": 2}, 1, 2)
        with self.assertRaises(whttp.InvalidData):
            openmeteo.parse([], 1, 2)

    def test_params_use_coordinates(self):
        p = openmeteo.build_params(50.06141234, 19.93661234)
        self.assertEqual((p["latitude"], p["longitude"]), ("50.0614", "19.9366"))
        self.assertEqual(p["timeformat"], "unixtime")
        self.assertEqual(p["forecast_days"], 14)
        self.assertNotIn("name", p)

    def test_roundtrip_dict(self):
        fc = fc_from()
        again = type(fc).from_dict(json.loads(json.dumps(fc.to_dict())))
        self.assertEqual(again, fc)


class Present(unittest.TestCase):
    def test_number_format(self):
        self.assertEqual(present.num(-3.24, 1, "pl"), "−3,2")
        self.assertEqual(present.num(-3.24, 1, "en"), "−3.2")
        self.assertEqual(present.num(-0.2, 0, "pl"), "0")          # never "−0"
        self.assertEqual(present.num(None), "—")
        self.assertEqual(present.distance(25000, "pl"), "25 km")
        self.assertEqual(present.distance(1234, "pl"), "1,2 km")
        self.assertEqual(present.distance(35, "pl"), "35 m")

    def test_forecast_pl(self):
        p = present.present_forecast(fc_from(), None, "pl", now=FETCHED + 300)
        self.assertEqual(p["hours"][0]["label"], "Teraz")
        self.assertEqual(p["days"][0]["label"], "Dziś")
        self.assertEqual(p["days"][1]["label"], "Jutro")
        self.assertTrue(p["current"]["dateLong"].startswith("sobota, 5 grudnia"))
        self.assertEqual(p["current"]["sunrise"], "07:22")         # point's local time, not UTC
        self.assertFalse(p["meta"]["stale"])
        self.assertIn("Open-Meteo", p["meta"]["provider"])
        self.assertTrue(p["days"][8]["lowConfidence"])
        self.assertFalse(p["days"][6]["lowConfidence"])

    def test_forecast_en_has_no_polish(self):
        p = present.present_forecast(fc_from(), None, "en", now=FETCHED + 300)
        blob = json.dumps(p, ensure_ascii=False)
        self.assertNotRegex(blob, r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
        self.assertTrue(p["current"]["dateLong"].startswith("Saturday, December 5"))

    def test_hours_roll_forward(self):
        p = present.present_forecast(fc_from(), None, "pl", now=FETCHED + 3 * 3600 + 60)
        self.assertEqual(p["hours"][0]["hour"], "16:00")
        self.assertEqual(len(p["hours"]), 48)
        self.assertEqual(len(p["days"][1]["hours"]), 24)          # every day has its hours for the details

    def test_units(self):
        p = present.present_forecast(fc_from(), None, "en", now=FETCHED, units=present.Units("f", "ms"))
        c = FIXTURE["current"]
        self.assertAlmostEqual(p["current"]["tempRaw"], c["temperature_2m"] * 9 / 5 + 32)
        self.assertEqual(p["current"]["temp"], present.num(c["temperature_2m"] * 9 / 5 + 32, 0, "en"))
        self.assertEqual(p["current"]["wind"], present.num(c["wind_speed_10m"] / 3.6, 1, "en"))
        self.assertEqual(p["units"], {"temp": "°F", "wind": "m/s", "tempKey": "f", "windKey": "ms"})
        self.assertAlmostEqual(p["hours"][0]["gustsRaw"], FIXTURE["hourly"]["wind_gusts_10m"][13] / 3.6, delta=0.001)
        mph = present.present_forecast(fc_from(), None, "pl", now=FETCHED, units=present.Units("c", "mph"))
        self.assertEqual(mph["current"]["wind"], present.num(c["wind_speed_10m"] / 1.609344, 0, "pl"))
        self.assertEqual(present.Units("x", "y").labels()["temp"], "°C")       # bad settings → metric
        # differences convert without the +32 offset
        self.assertEqual(present.Units("f").t_delta(-5), -9)

    def test_missing_values_are_gaps_not_zeros(self):
        d = copy.deepcopy(FIXTURE)
        d["hourly"]["precipitation"][14] = None
        d["hourly"]["temperature_2m"][15] = None
        p = present.present_forecast(fc_from(d), None, "pl", now=FETCHED)
        self.assertIsNone(p["hours"][1]["precipRaw"])
        self.assertIsNone(p["hours"][2]["tempRaw"])
        self.assertEqual(p["hours"][2]["temp"], "—")

    def test_day_details(self):
        p = present.present_forecast(fc_from(), None, "pl", now=FETCHED)
        d = p["days"][3]
        for k in ("hi", "lo", "feelsHi", "feelsLo", "chance", "precip", "wind", "gusts", "clouds", "sunrise", "sunset",
                  "condition"):
            self.assertNotEqual(d[k], "", k)
        self.assertTrue(d["hasFeels"])
        self.assertEqual(d["hours"][0]["hour"], "00:00")
        self.assertTrue(0 <= p["current"]["sunProgress"] <= 1)      # 13:30 is between sunrise and sunset

    def test_stale(self):
        p = present.present_forecast(fc_from(), None, "pl", now=FETCHED + 3 * 3600)
        self.assertTrue(p["meta"]["stale"])

    def test_nowcast(self):
        d = copy.deepcopy(FIXTURE)
        d["minutely_15"]["precipitation"] = [0.0] * 16
        self.assertEqual(present.present_forecast(fc_from(d), None, "pl", now=FETCHED)["current"]["nowcast"],
                         strings.PL["w.nowcast.dry"])
        d["minutely_15"]["precipitation"] = [0.4, 0.3, 0.0] + [0.0] * 13
        self.assertIn("30 min", present.present_forecast(fc_from(d), None, "pl", now=FETCHED)["current"]["nowcast"])
        d["minutely_15"]["precipitation"] = [0.0, 0.0, 0.2] + [0.0] * 13
        self.assertIn("Opady od", present.present_forecast(fc_from(d), None, "pl", now=FETCHED)["current"]["nowcast"])

    def test_trace_precipitation_is_consistent(self):
        """Open-Meteo: code 61 "slight rain" with 0.0 mm (amounts are rounded to 0.1 mm)."""
        d = copy.deepcopy(FIXTURE)
        d["current"]["weather_code"] = 61
        d["current"]["precipitation"] = 0.0
        d["minutely_15"]["precipitation"] = [0.0] * 16
        d["minutely_15"]["weather_code"] = [61, 61] + [3] * 14
        cur = present.present_forecast(fc_from(d), None, "pl", now=FETCHED)["current"]
        self.assertEqual(cur["condition"], "Słaby deszcz")
        self.assertEqual(cur["precip"], "< 0,1")
        self.assertTrue(cur["trace"])
        self.assertEqual(cur["nowcast"], strings.PL["w.nowcast.trace"])
        self.assertEqual(cur["icon"], "rain")
        # a measurable amount is not a trace; a dry code with 0.0 mm stays plain dry
        d["current"]["precipitation"] = 0.3
        cur = present.present_forecast(fc_from(d), None, "pl", now=FETCHED)["current"]
        self.assertEqual(cur["condition"], "Słaby deszcz")
        self.assertEqual(cur["precip"], "0,3")
        d["current"]["weather_code"] = 3
        d["current"]["precipitation"] = 0.0
        d["minutely_15"]["weather_code"] = [3] * 16
        cur = present.present_forecast(fc_from(d), None, "pl", now=FETCHED)["current"]
        self.assertEqual(cur["nowcast"], strings.PL["w.nowcast.dry"])
        self.assertFalse(cur["trace"])

    def test_night_after_sunset_even_with_afternoon_data(self):
        """Cached data fetched in the afternoon (is_day=1) must not keep the sun up after sunset."""
        d = copy.deepcopy(FIXTURE)
        d["current"]["weather_code"] = 2                      # partly cloudy: sun by day
        sunset, sunrise = FIXTURE["daily"]["sunset"][0], FIXTURE["daily"]["sunrise"][0]
        cur = present.present_forecast(fc_from(d), None, "pl", now=FETCHED)["current"]
        self.assertTrue(cur["isDay"])
        self.assertEqual((cur["icon"], cur["sky"]), ("partly-day", "sun"))
        for now in (sunset + 60, sunset + 5 * 3600, sunrise - 600):   # evening, late evening, before dawn
            cur = present.present_forecast(fc_from(d), None, "pl", now=now)["current"]
            self.assertFalse(cur["isDay"], now)
            self.assertEqual((cur["icon"], cur["sky"]), ("partly-night", "night"), now)
        # without sunrise/sunset (polar day/night) the provider's flag decides
        self.assertTrue(present.is_day_now(sunset + 60, None, type("C", (), {"is_day": True})()))
        self.assertFalse(present.is_day_now(FETCHED, None, type("C", (), {"is_day": False})()))

    def test_precip_now_only_when_it_rains_or_snows(self):
        d = copy.deepcopy(FIXTURE)
        self.assertFalse(present.present_forecast(fc_from(d), None, "pl", now=FETCHED)["current"]["precipNow"])
        for code, mm in ((61, 0.0), (73, 0.4), (3, 0.5)):
            d["current"]["weather_code"], d["current"]["precipitation"] = code, mm
            self.assertTrue(present.present_forecast(fc_from(d), None, "pl", now=FETCHED)["current"]["precipNow"], code)

    def test_missing_shows_dash(self):
        d = copy.deepcopy(FIXTURE)
        d["current"]["wind_speed_10m"] = None
        self.assertEqual(present.present_forecast(fc_from(d), None, "pl", now=FETCHED)["current"]["wind"], "—")

    def test_location_low_accuracy(self):
        loc = Location(50.06, 19.93, "geoclue", 25000, "ipf fallback (from WiFi data)")
        v = present.present_location(loc, "pl")
        self.assertTrue(v["low"])
        self.assertEqual(v["quality"], "poor")
        self.assertIn("25 km", v["lowTitle"])
        self.assertIn("adresu IP", v["lowBody"])
        self.assertNotIn("fallback", json.dumps(v, ensure_ascii=False))   # no English GeoClue text in PL
        v = present.present_location(Location(50.06, 19.93, "place", None, name="Dom"), "pl")
        self.assertFalse(v["low"])
        self.assertEqual(v["title"], "Dom")
        self.assertEqual(v["quality"], "exact")

    def test_location_nearby_and_auto_place(self):
        loc = Location(49.299, 19.9489, "geoclue", 25000, "ipf fallback (from WiFi data)", nearby="Zakopane")
        v = present.present_location(loc, "pl")
        self.assertEqual(v["title"], "Zakopane (w pobliżu)")
        self.assertEqual(v["confirmText"], "To moje miejsce: Zakopane")
        v = present.present_location(Location(49.299, 19.9489, "geoclue", 40, "WiFi", nearby="Zakopane"), "en")
        self.assertEqual(v["title"], "Zakopane")
        v = present.present_location(Location(49.299, 19.9489, "auto-place", None, "ipf", name="Zakopane",
                                              fix_accuracy=25000), "pl")
        self.assertTrue(v["autoPlace"])
        self.assertFalse(v["low"])
        self.assertEqual(v["title"], "Zakopane")
        self.assertIn("±25 km", v["subtitle"])

    def test_location_unknown(self):
        v = present.present_location(None, "pl", error="denied")
        self.assertFalse(v["known"])
        self.assertEqual(v["error"], strings.PL["loc.err.denied"])


class Snow(unittest.TestCase):
    """The rain/snow switch (0.1.17): fresh snow in cm per hour and day, the side the switch starts on."""

    def snowy(self, cm=0.8, depth=0.18):
        d = copy.deepcopy(FIXTURE)
        h = d["hourly"]
        start = h["time"].index(next(t for t in h["time"] if t >= FETCHED - 1800))
        h["snowfall"] = [0.0] * len(h["time"])
        for i in range(start + 4, start + 10):            # 6 snowy hours, 4 hours from now
            h["snowfall"][i] = cm
        h["snow_depth"] = [depth] * len(h["time"])
        d["daily"]["snowfall_sum"] = [4.8, 0.0, 0.0, 3.2] + [0.0] * (len(d["daily"]["time"]) - 4)
        return d

    def test_parse_snow_and_daily_clouds(self):
        fc = fc_from(self.snowy())
        self.assertAlmostEqual(fc.daily[0].snowfall_sum, 4.8)
        self.assertAlmostEqual(fc.hourly[0].snow_depth, 0.18)
        # cloud_cover_mean was requested but never mapped before 0.1.17 ("—" in 14 days)
        self.assertEqual(fc.daily[0].cloud_mean, FIXTURE["daily"]["cloud_cover_mean"][0])

    def test_snow_expected_starts_on_snow(self):
        p = present.present_forecast(fc_from(self.snowy()), None, "pl", now=FETCHED + 60)
        c = p["current"]
        self.assertEqual(c["precipAuto"], "snow")
        self.assertAlmostEqual(c["snow24Raw"], 4.8)
        self.assertEqual(c["snow24"], "5")
        self.assertRegex(c["snowPeak"], r"^najwięcej \d\d–\d\d$")
        self.assertEqual(c["snowDepth"], "pokrywa 18 cm")
        self.assertEqual(c["snowNext"], "")
        self.assertEqual(p["days"][0]["snow"], "4,8")
        self.assertIn("snowRaw", p["hours"][0])

    def test_no_snow_today_names_the_next_snowy_day(self):
        d = self.snowy(cm=0.0)
        p = present.present_forecast(fc_from(d), None, "pl", now=FETCHED + 60)
        c = p["current"]
        self.assertEqual(c["precipAuto"], "rain")
        self.assertEqual(c["snowPeak"], "")
        self.assertEqual(c["snowNext"], "Następny śnieg: wtorek, ok. 3 cm")   # day 3 after Saturday 5 Dec
        d["daily"]["snowfall_sum"] = [0.0] * len(d["daily"]["time"])
        c = present.present_forecast(fc_from(d), None, "pl", now=FETCHED + 60)["current"]
        self.assertEqual(c["snowNext"], "Bez śniegu w najbliższych dniach")

    def test_trace_snow_stays_rain_and_sleet_marks_rain(self):
        d = self.snowy(cm=0.01)
        d["hourly"]["precipitation"] = [0.5] * len(d["hourly"]["time"])
        c = present.present_forecast(fc_from(d), None, "pl", now=FETCHED + 60)["current"]
        self.assertEqual(c["precipAuto"], "rain")          # 0.06 cm in 24 h is not "snow expected"
        self.assertTrue(c["rainAlso"])

    def test_snow_en(self):
        c = present.present_forecast(fc_from(self.snowy()), None, "en", now=FETCHED + 60)["current"]
        self.assertEqual(c["snowDepth"], "snow cover 18 cm")
        self.assertTrue(c["snowPeak"].startswith("most "))


class Cache(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = ForecastCache(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_roundtrip(self):
        fc = fc_from()
        self.cache.save(fc)
        self.assertEqual(self.cache.load("open-meteo", LAT, LON), fc)
        self.assertEqual(self.cache.load("open-meteo", LAT - 0.0003, LON), fc)    # same ~100 m cell
        self.assertIsNone(self.cache.load("open-meteo", LAT + 0.01, LON))

    def test_corrupt_file_is_ignored(self):
        self.cache.save(fc_from())
        path = os.path.join(self.tmp.name, os.listdir(self.tmp.name)[0])
        with open(path, "w") as f:
            f.write("{broken")
        self.assertIsNone(self.cache.load("open-meteo", LAT, LON))
        self.assertTrue(os.path.exists(path + ".bad"))

    def test_prune(self):
        self.cache.save(fc_from())
        path = os.path.join(self.tmp.name, os.listdir(self.tmp.name)[0])
        old = time.time() - 30 * 86400
        os.utime(path, (old, old))
        self.assertEqual(self.cache.prune(), 1)

    def test_unwritable_dir_does_not_raise(self):
        c = ForecastCache("/proc/nonexistent/forecast")
        c.save(fc_from())
        self.assertIsNone(c.load("open-meteo", LAT, LON))


class _Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        path = self.path.split("?")[0]
        self.server.seen_ua = self.headers.get("User-Agent")
        if path == "/ok":
            body, code, hdrs = b'{"a": 1}', 200, {}
        elif path == "/limit":
            body, code, hdrs = b'{"error":true,"reason":"Too many"}', 429, {"Retry-After": "120"}
        elif path == "/bad":
            body, code, hdrs = b'{"error":true,"reason":"Latitude must be in range"}', 400, {}
        elif path == "/notjson":
            body, code, hdrs = b"<html>", 200, {}
        elif path == "/same":
            body, code, hdrs = b"", 304, {}
        else:
            body, code, hdrs = b"{}", 500, {}
        self.send_response(code)
        for k, v in hdrs.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)


class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_port}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_ok_and_user_agent(self):
        r = whttp.get_json(self.base + "/ok", {"x": "1,2"})
        self.assertEqual(r.data, {"a": 1})
        self.assertTrue(self.srv.seen_ua.startswith("linux-weather-near-you/"))
        self.assertNotIn("@", self.srv.seen_ua)              # no e-mail or personal data

    def test_rate_limited(self):
        with self.assertRaises(whttp.RateLimited) as cm:
            whttp.get_json(self.base + "/limit")
        self.assertEqual(cm.exception.retry_after, 120)

    def test_api_error_reason(self):
        with self.assertRaises(whttp.ApiError) as cm:
            whttp.get_json(self.base + "/bad")
        self.assertEqual(cm.exception.status, 400)
        self.assertIn("Latitude", cm.exception.reason)

    def test_server_error(self):
        with self.assertRaises(whttp.ApiError):
            whttp.get_json(self.base + "/boom")

    def test_not_json(self):
        with self.assertRaises(whttp.InvalidData):
            whttp.get_json(self.base + "/notjson")

    def test_not_modified(self):
        self.assertEqual(whttp.get_json(self.base + "/same").status, 304)

    def test_offline(self):
        with self.assertRaises(whttp.NetworkError):
            whttp.get_json("http://127.0.0.1:9/nothing", timeout=2)


class Geo(unittest.TestCase):
    def test_parse_coords(self):
        for text in ("50.0614, 19.9366", "50.0614,19.9366", "50,0614 19,9366", "50,0614; 19,9366",
                     "50.0614 N 19.9366 E", "50.0614N, 19.9366E", "50.0614° 19.9366°"):
            self.assertEqual(parse_coords(text), (50.0614, 19.9366), text)
        self.assertEqual(parse_coords("-33.86, 151.21"), (-33.86, 151.21))
        self.assertEqual(parse_coords("33.86S 70.65W"), (-33.86, -70.65))
        for bad in ("", "Kraków", "91, 10", "10, 200", "1 2 3", "abc def"):
            self.assertIsNone(parse_coords(bad), bad)

    def test_distance(self):
        self.assertAlmostEqual(distance_km(50.0614, 19.9366, 52.2297, 21.0122), 252, delta=2)
        self.assertEqual(distance_km(1, 1, 1, 1), 0)

    def test_fmt(self):
        self.assertEqual(fmt_coords(50.0614, -19.9366, "pl"), "50,0614° N, 19,9366° W")


class Strings(unittest.TestCase):
    def test_same_keys(self):
        self.assertEqual(set(strings.PL) - set(strings.EN), set())
        self.assertEqual(set(strings.EN) - set(strings.PL), set())

    def test_same_placeholders(self):
        fields = lambda s: sorted(re.findall(r"{(\w+)}", s))  # noqa: E731
        for k in strings.PL:
            self.assertEqual(fields(strings.PL[k]), fields(strings.EN[k]), k)

    def test_every_weather_code_has_text(self):
        for code in list(weathercodes.CODES) + [None, 1234]:
            cond = weathercodes.describe(code)["condition"]
            self.assertIn("cond." + cond, strings.PL)

    def test_qml_keys_exist(self):
        used = set()
        for dirpath, _d, files in os.walk(os.path.join(ROOT, "qml")):
            for name in files:
                if name.endswith(".qml"):
                    with open(os.path.join(dirpath, name), encoding="utf-8") as f:
                        src = f.read()
                    used |= set(re.findall(r"""(?:tr|App\.t|App\.tf)\(\s*"([\w.]+)\"""", src))
        self.assertTrue(used)
        # "map.layer." + name is built at run time: a prefix must start some keys
        missing = [k for k in used if (not any(x.startswith(k) for x in strings.PL) if k.endswith(".") else k not in strings.PL)]
        self.assertEqual(sorted(missing), [])

    def test_weather_icons_exist(self):
        icons = {v[1] for v in weathercodes.CODES.values()} | {v[2] for v in weathercodes.CODES.values()}
        for name in icons:
            self.assertTrue(os.path.exists(os.path.join(ROOT, "icons", "weather", name + ".svg")), name)


class Config(unittest.TestCase):
    def test_corrupt_settings_fall_back(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "settings.json")
            with open(p, "w") as f:
                f.write("[1, 2")
            s = Settings(p)
            self.assertEqual(s.get("language"), "pl")
            self.assertFalse(s.get("reverse_geocoding"))         # privacy default: off
            self.assertTrue(os.path.exists(p + ".bad"))

    def test_sanitize(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "settings.json")
            with open(p, "w") as f:
                json.dump({"language": "de", "places": [{"name": "A", "lat": 95, "lon": 1},
                                                        {"name": "B", "lat": 50, "lon": 19}],
                           "location_mode": "place", "active_place": 7}, f)
            s = Settings(p)
            self.assertEqual(s.get("language"), "pl")
            self.assertEqual([x["name"] for x in s.get("places")], ["B"])
            self.assertEqual(s.get("location_mode"), "auto")
            s.set("language", "en")
            self.assertEqual(Settings(p).get("language"), "en")

    def test_location_consent_migration(self):
        """A first start asks; settings from before 0.1.12 count as an earlier yes."""
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "settings.json")
            self.assertIsNone(Settings(p).get("location_consent"))
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"language": "pl", "last_location": None}, f)
            self.assertIs(Settings(p).get("location_consent"), True)
            s = Settings(p)
            s.set("location_consent", False)
            self.assertIs(Settings(p).get("location_consent"), False)
            s.set("location_consent", "maybe")
            self.assertIsNone(Settings(p).get("location_consent"))


class Quality(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(quality(None), "exact")
        self.assertEqual(quality(35), "precise")
        self.assertEqual(quality(800), "good")
        self.assertEqual(quality(4000), "approx")
        self.assertEqual(quality(25000), "poor")

    def test_how_located(self):
        self.assertEqual(present.how_located("ipf fallback (from WiFi data)"), "ip")
        self.assertEqual(present.how_located("WiFi"), "wifi")
        self.assertEqual(present.how_located("GPS"), "gps")
        self.assertEqual(present.how_located(""), "unknown")


class Maps(unittest.TestCase):
    def setUp(self):
        from weathernear import maps
        self.maps = maps
        self.view = maps.View(49.299, 19.9489, 5.0, 1000, 600)

    def test_projection_roundtrip(self):
        x, y = self.view.xy(49.299, 19.9489)
        self.assertAlmostEqual(x, 500)
        self.assertAlmostEqual(y, 300)
        s, w, n, e = self.view.bounds()
        self.assertAlmostEqual(self.view.xy(n, w)[0], 0, places=6)
        self.assertAlmostEqual(self.view.xy(n, w)[1], 0, places=6)
        self.assertAlmostEqual(self.view.xy(s, e)[1], 600, places=6)

    def test_base_map_and_towns(self):
        b = self.maps.base_map(self.view)
        self.assertTrue(b["land"].startswith("M"))
        sea = self.maps.base_map(self.maps.View(38.72, -9.14, 5.0, 1000, 600))     # Lisbon: a coast
        self.assertTrue(sea["coast"])
        names = [t["name"] for t in b["towns"]]
        self.assertIn("Kraków", names)
        for t in b["towns"]:
            self.assertTrue(0 <= t["x"] <= 1000 and 0 <= t["y"] <= 600)

    def test_radar_tiles_cover_view(self):
        tiles = self.maps.radar_tiles(self.view)
        self.assertTrue(all(t["z"] == 7 for t in tiles))
        self.assertLessEqual(min(t["px"] for t in tiles), 0)
        self.assertGreaterEqual(max(t["px"] + t["pw"] for t in tiles), 1000)
        self.assertLessEqual(min(t["py"] for t in tiles), 0)
        self.assertGreaterEqual(max(t["py"] + t["ph"] for t in tiles), 600)

    def _grid(self, value=1.0):
        n = self.maps.GRID
        row = [value] * n
        return {"times": [0, 3600], "temp": [[list(row) for _ in range(n)] for _ in range(2)],
                "precip": [[list(row) for _ in range(n)] for _ in range(2)],
                "wind": [[[10.0] * n for _ in range(n)] for _ in range(2)],
                "dir": [[[270.0] * n for _ in range(n)] for _ in range(2)]}

    def test_field_interpolation_and_gaps(self):
        g = self._grid(4.0)
        g["temp"][0][0][0] = None                      # south-west corner missing
        f = self.maps.field_values(g, "temp", 0, 18)
        self.assertEqual(f[0][9], 4.0)
        self.assertIsNone(f[-1][0])                    # bottom-left = south-west: stays a gap
        self.assertEqual(self.maps.colour("precip", None), (0, 0, 0, 0))
        self.assertEqual(self.maps.colour("precip", 0.0)[3], 0)        # no rain → transparent
        self.assertGreater(self.maps.colour("precip", 5.0)[3], 150)

    def test_wind_from_west_blows_east(self):
        u, v = self.maps.wind_uv(self._grid(), 0)
        self.assertAlmostEqual(u[0], 10.0)             # wind FROM 270° (west) moves particles east (+x)
        self.assertAlmostEqual(v[0], 0.0, places=6)

    def test_fetch_grid_parses_and_caches(self):
        calls = []
        n = self.maps.GRID

        def fake(url, params):
            calls.append(params)
            pts = len(params["latitude"].split(","))
            hourly = {"time": [1, 2], "temperature_2m": [1.0, 2.0], "precipitation": [0.0, 0.5],
                      "wind_speed_10m": [5.0, 6.0], "wind_direction_10m": [90.0, 90.0], "cloud_cover": [10, 20]}
            return whttp.Response(200, [{"hourly": hourly, "utc_offset_seconds": 3600}] * pts, {})
        self.maps._grid_cache.clear()
        g = self.maps.fetch_grid(self.view, get_json=fake, now=1000, disk=False)
        self.assertEqual(len(calls[0]["latitude"].split(",")), n * n)
        self.assertEqual(g["precip"][1][0][0], 0.5)
        self.assertEqual(g["precip"][0][0][0], 0.0)     # no code: plain dry
        self.maps.fetch_grid(self.view, get_json=fake, now=1000 + 60, disk=False)
        self.assertEqual(len(calls), 1)                 # reused within the hour

        def trace(url, params):
            pts = len(params["latitude"].split(","))
            hourly = {"time": [1, 2], "temperature_2m": [1.0, 2.0], "precipitation": [0.0, 0.0],
                      "wind_speed_10m": [5.0, 6.0], "wind_direction_10m": [90.0, 90.0], "cloud_cover": [100, 100],
                      "weather_code": [51, 3]}
            return whttp.Response(200, [{"hourly": hourly, "utc_offset_seconds": 3600}] * pts, {})
        self.maps._grid_cache.clear()
        g = self.maps.fetch_grid(self.view, get_json=trace, now=1000, disk=False)
        self.assertEqual(g["precip"][0][0][0], self.maps.TRACE)   # drizzle code, 0.0 mm → faint trace
        self.assertEqual(g["precip"][1][0][0], 0.0)
        self.assertGreater(self.maps.colour("precip", self.maps.TRACE)[3], 0)
        self.assertEqual(self.maps.colour("precip", 0.0)[3], 0)
        self.assertTrue(all(x["value"] >= 0.2 for x in self.maps.legend("precip")))

    def test_grid_has_snow_in_the_same_request(self):
        calls = []

        def fake(url, params):
            calls.append(params)
            pts = len(params["latitude"].split(","))
            hourly = {"time": [1, 2], "temperature_2m": [-3.0, -4.0], "precipitation": [0.4, 1.0], "snowfall": [0.3, 1.4],
                      "wind_speed_10m": [5.0, 6.0], "wind_direction_10m": [90.0, 90.0], "cloud_cover": [100, 100]}
            return whttp.Response(200, [{"hourly": hourly, "utc_offset_seconds": 3600}] * pts, {})
        self.maps._grid_cache.clear()
        g = self.maps.fetch_grid(self.view, get_json=fake, now=1000, disk=False)
        self.assertIn("snowfall", calls[0]["hourly"].split(","))
        self.assertEqual(len(calls), 1)                 # one request for rain and snow
        self.assertEqual(g["snow"][1][0][0], 1.4)
        self.assertEqual(self.maps.colour("snow", 0.0)[3], 0)
        self.assertGreater(self.maps.colour("snow", 2.0)[3], 150)
        # a cached grid from before 0.1.17 (no snow) is fetched again
        old = dict(g)
        del old["snow"]
        self.maps._grid_cache.clear()
        self.maps._grid_cache[next(iter([(round(self.view.lat0, 1), round(self.view.lon0, 1), round(self.view.span, 1),
                                          round(self.view.h / self.view.w, 2))]))] = old
        self.maps.fetch_grid(self.view, get_json=fake, now=1000 + 60, disk=False)
        self.assertEqual(len(calls), 2)

        def bad(url, params):
            return whttp.Response(200, [{"hourly": {}}], {})
        self.maps._grid_cache.clear()
        with self.assertRaises(whttp.InvalidData):
            self.maps.fetch_grid(self.view, get_json=bad, disk=False)

    def test_grid_survives_restart_on_disk(self):
        import tempfile
        n = self.maps.GRID

        def fake(url, params):
            pts = len(params["latitude"].split(","))
            hourly = {"time": [1], "temperature_2m": [1.0], "precipitation": [0.0], "wind_speed_10m": [5.0],
                      "wind_direction_10m": [90.0], "cloud_cover": [10], "cape": [0.0], "lightning_potential": [None],
                      "weather_code": [3]}
            return whttp.Response(200, [{"hourly": hourly}] * pts, {})

        def boom(url, params):
            raise AssertionError("must not hit the network again")
        with tempfile.TemporaryDirectory() as d:
            os.environ["WNY_HOME"] = d
            try:
                self.maps._grid_cache.clear()
                self.maps.fetch_grid(self.view, get_json=fake, now=5000)
                self.maps._grid_cache.clear()                       # "restart"
                g = self.maps.fetch_grid(self.view, get_json=boom, now=5000 + 600)
                self.assertEqual(len(g["temp"][0]), n)
            finally:
                os.environ.pop("WNY_HOME", None)


class Alerts(unittest.TestCase):
    def fc(self, **over):
        d = copy.deepcopy(FIXTURE)
        for k, (idx, val) in over.items():
            for i, v in zip(idx, val):
                d["hourly"][k][i] = v
        return fc_from(d)

    def base_hour(self):
        from weathernear import alerts  # noqa: F401
        return next(i for i, t in enumerate(FIXTURE["hourly"]["time"]) if t >= FETCHED - 1800)

    def test_quiet_weather_no_alerts(self):
        from weathernear import alerts
        d = copy.deepcopy(FIXTURE)
        for k in ("precipitation", "snowfall"):
            d["hourly"][k] = [0.0] * len(d["hourly"][k])
        d["hourly"]["weather_code"] = [3] * len(d["hourly"]["weather_code"])
        self.assertEqual(alerts.find(fc_from(d), now=FETCHED), [])

    def test_heavy_rain_snowstorm_thunderstorm(self):
        from weathernear import alerts
        h = self.base_hour()
        d = copy.deepcopy(FIXTURE)
        n = len(d["hourly"]["time"])
        d["hourly"]["precipitation"] = [0.0] * n
        d["hourly"]["snowfall"] = [0.0] * n
        d["hourly"]["weather_code"] = [3] * n
        d["hourly"]["precipitation"][h + 2] = 6.0                      # heavy rain in 2 h
        d["hourly"]["snowfall"][h + 5] = 2.0                           # snow + strong gusts in 5 h
        d["hourly"]["wind_gusts_10m"][h + 5] = 60.0
        d["hourly"]["weather_code"][h + 8] = 95                        # thunderstorm in 8 h
        d["hourly"]["weather_code"][h + 20] = 95                       # beyond 12 h: not yet
        ev = alerts.find(fc_from(d), now=FETCHED)
        self.assertEqual([e["kind"] for e in ev], ["rain", "snow", "storm"])
        title, body = alerts.text(ev[0], fc_from(d), "Zakopane", "pl")
        self.assertEqual(title, "Ulewa — Zakopane")
        self.assertIn("6,0 mm/h", body)
        self.assertIn("nie oficjalne", body)

    def test_once_per_event_and_switches(self):
        from weathernear import alerts
        h = self.base_hour()
        d = copy.deepcopy(FIXTURE)
        n = len(d["hourly"]["time"])
        d["hourly"]["weather_code"] = [3] * n
        d["hourly"]["weather_code"][h + 1] = 96
        fc = fc_from(d)
        first = alerts.to_notify(fc, {"storm": True}, {}, now=FETCHED)
        self.assertEqual(len(first), 1)
        notified = {alerts.key(first[0]): FETCHED}
        self.assertEqual(alerts.to_notify(fc, {"storm": True}, notified, now=FETCHED + 600), [])
        self.assertEqual(alerts.to_notify(fc, {"storm": False}, {}, now=FETCHED), [])
        self.assertEqual(alerts.prune(notified, now=FETCHED + 3 * 86400), {})


class Storms(unittest.TestCase):
    def test_risk_levels(self):
        from weathernear.maps import storm_risk
        self.assertEqual(storm_risk(0, 0, 3), 0.0)
        self.assertEqual(storm_risk(500, None, 3), 1.0)
        self.assertEqual(storm_risk(1200, None, 2), 2.0)
        self.assertEqual(storm_risk(0, 2.5, 3), 2.0)
        self.assertEqual(storm_risk(None, None, 95), 3.0)
        self.assertIsNone(storm_risk(None, None, None))

    def test_storms_near_and_sample(self):
        from weathernear import maps
        n = maps.GRID
        lats = [48.7 + i * 0.15 for i in range(n)]
        lons = [19.4 + j * 0.15 for j in range(n)]
        storm = [[[0.0] * n for _ in range(n)] for _ in range(3)]
        storm[2][n - 1][n - 1] = 3.0                   # far north-east corner, hour 2
        storm[1][5][5] = 2.0                           # close by, hour 1
        g = {"times": [0, 1, 2], "lats": lats, "lons": lons, "storm": storm,
             "temp": [[[float(j) for j in range(n)] for _ in range(n)]] * 3}
        near = maps.storms_near(g, 49.3, 20.0)
        self.assertIsNone(near[0])
        self.assertEqual(near[1]["risk"], 2.0)
        self.assertLess(near[1]["km"], 30)
        self.assertEqual(near[2]["dir"], "NE")
        self.assertAlmostEqual(maps.sample(g, "temp", 0, 49.3, 19.4 + 0.15 * 2.5), 2.5)
        self.assertIsNone(maps.sample(g, "temp", 0, 60.0, 18.0))


class GeoClueErrors(unittest.TestCase):
    """Error kinds must not depend on the system language (GLib messages are translated)."""

    def setUp(self):
        try:
            from gi.repository import Gio, GLib
        except ImportError:  # pragma: no cover
            self.skipTest("python3-gi not installed")
        from weathernear.location.geoclue import GeoClueLocator
        self.Gio, self.GLib, self.kind = Gio, GLib, GeoClueLocator._error_kind

    def err(self, domain, code, msg):
        return self.GLib.Error.new_literal(domain, msg, code)

    def test_timeout_in_polish(self):
        e = self.err(self.Gio.io_error_quark(), int(self.Gio.IOErrorEnum.TIMED_OUT), "Przekroczono czas oczekiwania")
        self.assertEqual(self.kind(e), "timeout")

    def test_other_errors(self):
        e = self.err(self.Gio.io_error_quark(), int(self.Gio.IOErrorEnum.FAILED), "coś poszło nie tak")
        self.assertEqual(self.kind(e), "failed")


if __name__ == "__main__":
    unittest.main()
