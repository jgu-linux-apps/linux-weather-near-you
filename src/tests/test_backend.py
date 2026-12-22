"""Backend flow with a fake provider and a fake GeoClue (needs PySide6, skipped without it)."""
import copy
import json
import os
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

try:
    from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer
except ImportError:  # pragma: no cover
    QCoreApplication = None

from weathernear import http as whttp  # noqa: E402
from weathernear.providers import openmeteo  # noqa: E402

with open(os.path.join(HERE, "fixtures", "openmeteo_krakow.json"), encoding="utf-8") as _f:
    FIXTURE = json.load(_f)

DAY = 86400


def fixture_for(now):
    """FIXTURE moved by whole days so its "current" time is the nearest to now.

    The backend drops hours and days that are already over, using the real
    clock, so a fixed recording expires. Whole days keep hourly steps on the
    hour and daily entries at local midnight."""
    d = copy.deepcopy(FIXTURE)
    shift = round((now - d["current"]["time"]) / DAY) * DAY
    d["current"]["time"] += shift
    for section, keys in (("minutely_15", ("time",)), ("hourly", ("time",)),
                          ("daily", ("time", "sunrise", "sunset"))):
        for k in keys:
            d[section][k] = [t + shift for t in d[section][k]]
    return d


class FakeProvider:
    id = "open-meteo"
    min_interval = 600

    def __init__(self):
        self.calls = []
        self.fail = None
        self.gate = None            # threading.Event: hold the fetch until set

    def fetch(self, lat, lon, previous=None):
        self.calls.append((lat, lon))
        if self.gate is not None:
            self.gate.wait(5)
        if self.fail:
            raise self.fail
        now = time.time()
        return openmeteo.parse(fixture_for(now), lat, lon, fetched_at=now), None


class FakeLocator:
    def __init__(self, on_fix, on_error):
        self.on_fix, self.on_error, self.started = on_fix, on_error, 0

    def start(self):
        self.started += 1

    def stop(self):
        pass

    def refresh(self):
        self.start()


@unittest.skipIf(QCoreApplication is None, "PySide6 not installed")
class BackendFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qtapp
        cls.app = qtapp.app()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["WNY_HOME"] = self.tmp.name
        from weathernear.backend import Backend
        from weathernear.cache import ForecastCache
        from weathernear.config import Settings
        self.provider = FakeProvider()
        self.locators = []

        def factory(fix, err):
            loc = FakeLocator(fix, err)
            self.locators.append(loc)
            return loc
        self.settings = Settings(os.path.join(self.tmp.name, "settings.json"))
        self.settings.data["location_consent"] = True        # answered "yes" (see Consent tests)
        self.b = Backend(settings=self.settings, cache=ForecastCache(os.path.join(self.tmp.name, "cache")),
                         provider=self.provider, locator_factory=factory)

    def tearDown(self):
        self.b.shutdown()
        self.tmp.cleanup()
        os.environ.pop("WNY_HOME", None)

    def wait(self, cond, timeout=3.0):
        end = time.time() + timeout
        while time.time() < end:
            self.app.processEvents(QEventLoop.AllEvents, 50)
            if cond():
                return True
        return False

    # ---- rain / snow switch (0.1.17) ----
    def test_precip_mode_auto_and_by_hand(self):
        self.b.start()
        self.b.useCoordinates("49.299, 19.9489", "Zakopane")
        self.assertTrue(self.wait(lambda: self.b.view.get("hasData")))
        seen = []
        self.b.precipModeChanged.connect(lambda: seen.append(self.b.precipMode))
        auto = self.b.view["current"]["precipAuto"]
        self.assertEqual(self.b.precipMode, auto)
        other = "rain" if auto == "snow" else "snow"
        self.b.setPrecipMode(other)
        self.assertEqual(self.b.precipMode, other)
        self.assertEqual(seen[-1], other)
        self.b.setPrecipMode("hail")                       # unknown sides are ignored
        self.assertEqual(self.b.precipMode, other)
        self.b._rebuild()                                  # a refresh keeps the hand-picked side
        self.assertEqual(self.b.precipMode, other)
        self.b.useCoordinates("50.0614, 19.9366", "Kraków")  # another place starts on auto again
        self.assertTrue(self.wait(lambda: self.b.precipMode == auto))

    # ---- in-app location consent (0.1.12) ----
    def fresh(self):
        self.settings.data["location_consent"] = None          # a first start: nothing answered yet

    def fix(self, lat=50.0614, lon=19.9366):
        self.locators[-1].on_fix({"lat": lat, "lon": lon, "accuracy": 40.0, "description": "WiFi",
                                  "timestamp": int(time.time())})

    def test_first_start_asks_before_geoclue(self):
        self.fresh()
        self.settings.data["last_location"] = {"lat": 49.299, "lon": 19.9489, "accuracy": 30, "description": "",
                                               "timestamp": 1}
        asked = []
        self.b.consentRequested.connect(lambda: asked.append(1))
        self.b.start()
        self.assertEqual(self.locators, [])                    # GeoClue not even created
        self.assertEqual(self.b.locationConsent, "ask")
        self.assertEqual(self.b.location["errorKind"], "consent")
        self.assertFalse(self.b.location["known"])             # an old position is not used either
        self.assertEqual(self.provider.calls, [])
        self.b.setLocationConsent(True)
        self.assertEqual(self.b.locationConsent, "yes")
        self.assertEqual(self.locators[0].started, 1)
        self.fix()
        self.assertTrue(self.wait(lambda: self.b.view.get("hasData")))
        self.assertTrue(self.settings.get("location_consent"))

    def test_no_forgets_the_position_and_keeps_places(self):
        self.b.start()
        self.fix()
        self.assertTrue(self.wait(lambda: self.b.view.get("hasData")))
        self.b.setLocationConsent(False)
        self.assertEqual(self.b.locationConsent, "no")
        self.assertIsNone(self.settings.get("last_location"))
        self.assertFalse(self.b.location["known"])
        self.assertEqual(self.b.location["errorKind"], "off")
        self.assertFalse(self.b.view.get("hasData"))
        self.fix(49.299, 19.9489)                              # a late fix from GeoClue is ignored
        self.assertFalse(self.b.location["known"])
        # a place still works without GeoClue
        self.assertEqual(self.b.useCoordinates("49.299, 19.9489", "Zakopane"), "")
        self.assertTrue(self.wait(lambda: self.b.view.get("hasData")))
        self.assertEqual(self.b.location["title"], "Zakopane")

    def test_my_location_after_no_asks_again(self):
        self.settings.data["location_consent"] = False
        self.b.start()
        self.assertEqual(self.locators, [])
        self.assertEqual(self.b.location["errorKind"], "off")
        asked = []
        self.b.consentRequested.connect(lambda: asked.append(1))
        self.b.relocate()
        self.assertEqual(asked, [1])
        self.assertEqual(self.locators, [])
        self.b.setLocationConsent(True)
        self.assertEqual(self.locators[0].started, 1)

    def test_fix_fetches_and_presents(self):
        self.b.start()
        self.assertFalse(self.b.view["hasData"])
        self.assertEqual(self.locators[0].started, 1)
        self.locators[0].on_fix({"lat": 50.0614, "lon": 19.9366, "accuracy": 40.0, "description": "WiFi",
                                 "timestamp": int(time.time())})
        self.assertTrue(self.wait(lambda: self.b.view.get("hasData")))
        self.assertEqual(self.provider.calls, [(50.0614, 19.9366)])     # exact coordinates, not a city
        self.assertEqual(self.b.location["quality"], "precise")
        self.assertFalse(self.b.location["low"])
        self.assertEqual(self.b.view["status"]["kind"], "")
        # last fix remembered for the next start
        self.assertAlmostEqual(self.settings.get("last_location")["lat"], 50.0614)

    def test_small_move_does_not_refetch(self):
        self.b.start()
        fix = {"lat": 50.0614, "lon": 19.9366, "accuracy": 40.0, "description": "", "timestamp": 1}
        self.locators[0].on_fix(fix)
        self.wait(lambda: self.b.view.get("hasData"))
        self.locators[0].on_fix({**fix, "lat": 50.0634})                 # ~220 m
        self.wait(lambda: False, 0.3)
        self.assertEqual(len(self.provider.calls), 1)

    def test_offline_keeps_cached_data(self):
        self.b.start()
        self.locators[0].on_fix({"lat": 50.0614, "lon": 19.9366, "accuracy": 40.0, "description": "", "timestamp": 1})
        self.wait(lambda: self.b.view.get("hasData"))
        self.provider.fail = whttp.NetworkError("down")
        self.b._last_fetch.clear()
        self.b.refresh(True)
        self.assertTrue(self.wait(lambda: self.b.view["status"]["kind"] == "offline"))
        self.assertTrue(self.b.view["hasData"])
        self.assertEqual(self.b.view["status"]["severity"], "warning")
        self.assertTrue(self.b.retry_timer.isActive())

    def test_rate_limit_waits(self):
        self.provider.fail = whttp.RateLimited(240)
        self.settings.set("last_location", {"lat": 52.23, "lon": 21.01, "accuracy": 20000, "description": "", "timestamp": 1})
        self.b.start()
        self.assertTrue(self.wait(lambda: self.b.view["status"]["kind"] == "rate_limited"))
        self.assertGreater(self.b.retry_timer.remainingTime(), 200 * 1000)
        self.assertTrue(self.b.location["isLast"])
        self.assertTrue(self.b.location["low"])                           # 20 km → suggest picking by hand

    def test_location_error_without_place(self):
        self.b.start()
        self.locators[0].on_error("denied", "")
        self.assertEqual(self.b.location["errorKind"], "denied")
        self.assertFalse(self.b.location["known"])
        self.assertEqual(self.provider.calls, [])

    def test_manual_place_and_back(self):
        self.b.start()
        self.assertEqual(self.b.useCoordinates("50,0614 19,9366", "Dom"), "")
        self.assertTrue(self.wait(lambda: self.b.view.get("hasData")))
        self.assertEqual(self.b.location["title"], "Dom")
        self.assertEqual(self.b.location["quality"], "exact")
        self.assertEqual(self.b.places[0]["active"], True)
        self.assertNotEqual(self.b.useCoordinates("north pole please", ""), "")
        self.b.removePlace(0)
        self.assertEqual(self.settings.get("location_mode"), "auto")

    def test_language_switch(self):
        self.b.start()
        self.b.useCoordinates("50.0614, 19.9366", "")
        self.wait(lambda: self.b.view.get("hasData"))
        self.b.setLanguage("en")
        self.assertEqual(self.b.view["hours"][0]["label"], "Now")
        self.assertEqual(self.b.t("nav.d14"), "14 days")

    # ---- 0.0.3 checks ----------------------------------------------------------------------
    def test_location_change_during_active_refresh(self):
        self.b.start()
        self.provider.gate = threading.Event()
        self.locators[0].on_fix({"lat": 49.299, "lon": 19.9489, "accuracy": 40.0, "description": "", "timestamp": 1})
        self.assertTrue(self.wait(lambda: self.b.busy))
        # the user moves 250 km while the first download is still running
        self.locators[0].on_fix({"lat": 52.2297, "lon": 21.0122, "accuracy": 40.0, "description": "", "timestamp": 2})
        self.provider.gate.set()
        self.assertTrue(self.wait(lambda: len(self.provider.calls) == 2 and not self.b.busy
                                  and self.b.forecast is not None and abs(self.b.forecast.lat - 52.2297) < 1e-6, 5))
        self.assertEqual(self.provider.calls[1], (52.2297, 21.0122))    # the new place was fetched afterwards

    def test_offline_then_back(self):
        self.provider.fail = whttp.NetworkError("down")
        self.b.start()
        self.locators[0].on_fix({"lat": 49.299, "lon": 19.9489, "accuracy": 40.0, "description": "", "timestamp": 1})
        self.assertTrue(self.wait(lambda: self.b.view["status"]["kind"] == "offline"))
        self.assertEqual(self.b.view["status"]["severity"], "error")       # nothing cached yet
        self.assertTrue(self.b.retry_timer.isActive())
        self.provider.fail = None                                            # connection is back
        self.b._last_fetch.clear()
        self.b.retry_timer.timeout.emit()
        self.assertTrue(self.wait(lambda: self.b.view.get("hasData")))
        self.assertEqual(self.b.view["status"]["kind"], "")
        self.assertFalse(self.b.retry_timer.isActive())

    def test_saved_place_used_when_fix_is_rough(self):
        self.b.addPlace("Zakopane", "PL", 49.299, 19.9489)
        self.b.start()
        rough = {"lat": 49.31, "lon": 19.96, "accuracy": 25000.0, "description": "ipf fallback", "timestamp": 1}
        self.locators[0].on_fix(rough)
        self.assertTrue(self.b.location["autoPlace"])
        self.assertEqual(self.b.location["title"], "Zakopane")
        self.assertFalse(self.b.location["low"])
        self.assertEqual(self.settings.get("location_mode"), "auto")        # still automatic
        # a precise fix 20 km away (travelling) wins over the saved place
        self.locators[0].on_fix({"lat": 49.4774, "lon": 20.0322, "accuracy": 30.0, "description": "WiFi", "timestamp": 2})
        self.assertFalse(self.b.location["autoPlace"])
        self.assertEqual(self.b.location["quality"], "precise")

    def test_confirm_nearby_place(self):
        self.b.start()
        self.locators[0].on_fix({"lat": 49.299, "lon": 19.9489, "accuracy": 25000.0,
                                 "description": "ipf fallback (from WiFi data)", "timestamp": 1})
        self.assertTrue(self.wait(lambda: self.b.location.get("nearby") == "Zakopane"))   # offline GeoNames
        self.assertEqual(self.b.location["confirmText"], "To moje miejsce: Zakopane")
        self.b.confirmNearbyPlace()
        self.assertEqual([p["name"] for p in self.settings.get("places")], ["Zakopane"])
        self.assertTrue(self.b.location["autoPlace"])

    def test_units_switch(self):
        self.b.start()
        self.b.useCoordinates("49.299, 19.9489", "Zakopane")
        self.assertTrue(self.wait(lambda: self.b.view.get("hasData")))
        c = FIXTURE["current"]
        self.b.setTempUnit("f")
        self.b.setWindUnit("ms")
        self.assertAlmostEqual(self.b.view["current"]["tempRaw"], c["temperature_2m"] * 9 / 5 + 32)
        self.assertEqual(self.b.view["units"]["wind"], "m/s")
        self.b.setTempUnit("c")
        self.assertAlmostEqual(self.b.view["current"]["tempRaw"], c["temperature_2m"])
        self.assertEqual(self.settings.get("wind_unit"), "ms")             # remembered

    def test_geoclue_trouble_with_known_location_is_soft(self):
        self.b.start()
        self.locators[0].on_fix({"lat": 49.299, "lon": 19.9489, "accuracy": 40.0, "description": "", "timestamp": 1})
        self.locators[0].on_error("timeout", "Timeout was reached")
        self.assertTrue(self.b.location["known"])                  # still has a place → no big banner
        self.assertEqual(self.b.location["errorKind"], "timeout")
        self.assertIn("spróbuję ponownie", self.b.location["note"])
        self.assertTrue(self.b.geo_retry.isActive())               # asks GeoClue again by itself
        started = self.locators[0].started
        self.b.geo_retry.timeout.emit()
        self.assertEqual(self.locators[0].started, started + 1)
        self.locators[0].on_fix({"lat": 49.299, "lon": 19.9489, "accuracy": 40.0, "description": "", "timestamp": 2})
        self.assertEqual(self.b.location["errorKind"], "")
        self.assertFalse(self.b.geo_retry.isActive())

    def test_alerts_notify_once(self):
        self.b.start()
        self.b.useCoordinates("49.299, 19.9489", "Zakopane")
        self.assertTrue(self.wait(lambda: self.b.view.get("hasData")))
        h = next(i for i, x in enumerate(self.b.forecast.hourly) if x.time >= time.time() - 1800)
        self.b.forecast.hourly[h + 1].weather_code = 95
        sent = []
        ev = self.b._check_alerts(sender=lambda t, b, urgent=False: sent.append((t, urgent)))
        self.assertEqual([e["kind"] for e in ev], ["storm"])
        self.assertEqual(sent, [("Burza — Zakopane", True)])
        self.b._check_alerts(sender=lambda t, b, urgent=False: sent.append(t))
        self.assertEqual(len(sent), 1)                       # announced once
        self.b._rebuild()
        self.assertEqual(self.b.view["alerts"][0]["kind"], "storm")
        self.b.setAlerts(False)
        self.assertEqual(self.b._check_alerts(sender=lambda *a, **k: sent.append(1)), [])


if __name__ == "__main__":
    unittest.main()
