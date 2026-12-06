"""Real lightning (EUMETSAT MTG LI via EUMETView WMS) and the dock temperature icon. Offline:
the WMS is replaced by a fake that serves capabilities and generated PNG pictures."""
import os
import sys
import tempfile
import time
import unittest
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

try:
    from PySide6.QtCore import QEventLoop
except ImportError:  # pragma: no cover
    QEventLoop = None

from weathernear import http as whttp, lightning  # noqa: E402

CAPS = ('<WMS_Capabilities><Capability><Layer><Layer queryable="1"><Name>li_afa</Name>'
        '<Dimension name="time" default="2026-12-05T21:30:00Z" units="ISO8601" nearestValue="1">'
        '2025-05-30T15:00:00.000Z/2026-12-05T21:30:00.000Z/PT5M</Dimension></Layer></Layer></Capability>'
        '</WMS_Capabilities>')
LATEST = 1796506200          # 2026-12-05T21:30:00Z


def png_with(points, box, w=lightning.PX_LON, h=lightning.PX_LAT, rgb=(0xff, 0xf0, 0xa0)):
    """A transparent picture of the box with coloured pixels at (lat, lon) points."""
    from PySide6.QtCore import QBuffer, QByteArray
    from PySide6.QtGui import QColor, QImage
    s, wst, n, e = box
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(0)
    for lat, lon in points:
        x = int((lon - wst) / (e - wst) * w)
        y = int((n - lat) / (n - s) * h)
        img.setPixelColor(x, y, QColor(*rgb, 255))
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QBuffer.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba.data())


class FakeWms:
    def __init__(self, strikes=None):
        self.strikes = strikes or {}          # unix time → [(lat, lon)]
        self.calls = []

    def __call__(self, url, params=None, **kw):
        self.calls.append((url, dict(params or {})))
        if params.get("request") == "GetCapabilities":
            return whttp.Response(200, CAPS.encode(), {})
        s, w, n, e = (float(v) for v in params["bbox"].split(","))
        from datetime import datetime
        ts = int(datetime.strptime(params["time"], "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=__import__("datetime").timezone.utc).timestamp())
        return whttp.Response(200, png_with(self.strikes.get(ts, []), (s, w, n, e)), {})


@unittest.skipIf(QEventLoop is None, "PySide6 missing")
class Lightning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qtapp
        cls.app = qtapp.app()

    def test_latest_from_capabilities(self):
        self.assertEqual(lightning.parse_latest(CAPS), LATEST)
        with self.assertRaises(whttp.InvalidData):
            lightning.parse_latest("<nothing/>")

    def test_area_is_rounded_and_contains_the_place(self):
        a = lightning.area(49.299, 19.9489)
        self.assertEqual(a, lightning.area(49.33, 19.96))          # nearby points share one box
        s, w, n, e = a
        self.assertTrue(s < 49.299 < n and w < 19.9489 < e)
        self.assertAlmostEqual(((s + n) / 2) % 0.25, 0.0)          # the exact point is never sent

    def test_pixels_become_cells(self):
        from PySide6.QtGui import QImage
        box = (47.0, 15.5, 52.0, 23.5)
        img = QImage.fromData(png_with([(49.03, 19.66)], box), "PNG").convertToFormat(QImage.Format.Format_ARGB32)
        cells = lightning.cells_from_image(img, box, 100)
        self.assertEqual(len(cells), 1)
        lat, lon, ts, lv = cells[0]
        self.assertAlmostEqual(lat, 49.03, delta=0.05)
        self.assertAlmostEqual(lon, 19.66, delta=0.06)
        self.assertEqual(ts, 100)
        self.assertEqual(lv, lightning.level_of(0xff, 0xf0, 0xa0))
        self.assertEqual(lightning.level_of(255, 252, 200), 1)       # pale yellow: one flash
        self.assertEqual(lightning.level_of(128, 0, 38), 20)         # dark red: 20+

    def test_monitor_fetches_30_minutes_once(self):
        lat, lon = 49.299, 19.9489
        wms = FakeWms({LATEST: [(49.23, 19.86)], LATEST - 1500: [(50.03, 19.96)]})
        mon = lightning.Monitor(get_bytes=wms)
        r = mon.update(lat, lon, now=1000)
        self.assertEqual(len(wms.calls), 1 + lightning.FRAMES)
        maps = [p for _u, p in wms.calls if p.get("request") == "GetMap"]
        self.assertEqual(maps[0]["bbox"], "%s,%s,%s,%s" % lightning.area(lat, lon))   # lat first (WMS 1.3.0)
        self.assertNotIn("49.299", urllib.parse.urlencode(maps[0]))
        self.assertEqual(maps[0]["time"], "2026-12-05T21:30:00Z")
        self.assertEqual(len(r["cells"]), 2)
        self.assertEqual(r["nearest"]["dir"], "SW")
        self.assertLess(r["nearest"]["km"], 15)
        self.assertIsNotNone(r["alert"])                            # fresh and within 30 km
        # the next update within the capabilities' TTL fetches nothing new
        mon.update(lat, lon, now=1060)
        self.assertEqual(len(wms.calls), 1 + lightning.FRAMES)

    def test_old_or_far_strikes_do_not_alert(self):
        lat, lon = 49.30, 19.95
        cells = [(49.23, 19.86, LATEST - 1200, 3),       # near but 20 min old
                 (49.93, 19.95, LATEST, 3)]              # fresh but ~70 km away
        r = lightning.summarize(cells, lat, lon, LATEST)
        self.assertIsNone(r["alert"])
        self.assertEqual(r["count"], 2)
        self.assertIsNone(lightning.summarize([(52.3, 19.95, LATEST, 1)], lat, lon, LATEST)["nearest"])  # > 100 km


@unittest.skipIf(QEventLoop is None, "PySide6 missing")
class BackendLightning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qtapp
        cls.app = qtapp.app()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["WNY_HOME"] = self.tmp.name
        from test_backend import FakeLocator, FakeProvider
        from weathernear.backend import Backend
        from weathernear.cache import ForecastCache
        from weathernear.config import Settings
        now = int(time.time()) // 300 * 300
        self.wms = FakeWms({now - 600: [(49.26, 19.89)]})
        caps = CAPS.replace("2026-12-05T21:30:00Z", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 600)))
        wms = self.wms

        def fake(url, params=None, **kw):
            if params.get("request") == "GetCapabilities":
                wms.calls.append((url, params))
                return whttp.Response(200, caps.encode(), {})
            return wms(url, params)
        self.settings = Settings(os.path.join(self.tmp.name, "settings.json"))
        self.settings.data["location_consent"] = True        # answered "yes" (see Consent tests)
        self.b = Backend(settings=self.settings, cache=ForecastCache(os.path.join(self.tmp.name, "c")),
                         provider=FakeProvider(), locator_factory=lambda f, e: FakeLocator(f, e),
                         lightning_monitor=lightning.Monitor(get_bytes=fake))
        self.sent = []
        import weathernear.notify as wn
        self._send, wn.send = wn.send, lambda t, b, urgent=False: self.sent.append((t, b))

    def tearDown(self):
        import weathernear.notify as wn
        wn.send = self._send
        self.b.shutdown()
        self.tmp.cleanup()
        os.environ.pop("WNY_HOME", None)

    def wait(self, cond, timeout=3.0):
        end = time.time() + timeout
        while time.time() < end:
            self.app.processEvents(QEventLoop.AllEvents, 30)
            if cond():
                return True
        return False

    def test_strike_nearby_notifies_once_and_shows_storm(self):
        self.b.start()
        self.b.useCoordinates("49.299, 19.9489", "Zakopane")
        self.assertTrue(self.wait(lambda: self.b.view.get("hasData")))
        self.b.refreshLightning()
        self.assertTrue(self.wait(lambda: self.b.lightning.get("state") == "ready"))
        self.assertTrue(self.wait(lambda: len(self.sent) == 1))
        self.assertIn("Zakopane", self.sent[0][0])
        self.assertTrue(self.b.lightning["any"])
        self.assertEqual(self.b.view["current"]["sky"], "storm")
        self.assertTrue(any("Błyski" in a["title"] for a in self.b.view["alerts"]))
        # the next picture with strikes still nearby: same stormy spell, no second notification
        self.b.refreshLightning()
        self.wait(lambda: False, 0.4)
        self.assertEqual(len(self.sent), 1)

    def test_switched_off_fetches_nothing(self):
        self.settings.set("lightning", False)
        self.b.start()
        self.b.useCoordinates("49.299, 19.9489", "Zakopane")
        self.wait(lambda: False, 0.3)
        self.assertEqual(self.wms.calls, [])
        self.assertEqual(self.b.lightning["state"], "off")


@unittest.skipIf(QEventLoop is None, "PySide6 missing")
class DockTemperatureIcon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qtapp
        cls.app = qtapp.app()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["WNY_HOME"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("WNY_HOME", None)

    def test_svg_has_badge_and_outlined_digits(self):
        from weathernear.dockicon import build_svg
        for dark in (False, True):
            svg = build_svg("−3°", dark)
            self.assertNotIn("<text", svg)                       # no font needed by the shell
            self.assertIn('d="M', svg)
            # dark theme: navy tile + navy digits on a pale badge; light: white digits on the gradient badge
            self.assertIn('fill="#151827" d="M' if dark else 'fill="#ffffff" d="M', svg)

    def test_writes_follows_theme_and_restores(self):
        from PySide6.QtCore import QObject, Signal
        from weathernear import dockicon

        class FakeBackend(QObject):
            changed = Signal()
            settingsChanged = Signal()

            def __init__(self):
                super().__init__()
                self.view = {"current": {"temp": "−3", "tempRaw": -3.2}}
                self.dockTemp = True

        class FakeSystem(QObject):
            darkChanged = Signal()
            dark = False

        b, s = FakeBackend(), FakeSystem()
        d = dockicon.DockIcon(b, s)
        d.update()
        icon = os.path.join(dockicon.icon_dir(), "linux-weather-near-you.svg")
        self.assertTrue(icon.startswith(self.tmp.name))
        with open(icon, encoding="utf-8") as f:
            light = f.read()
        self.assertIn("(light)", light)
        for v in ("light", "dark"):
            self.assertTrue(os.path.exists(os.path.join(dockicon.state_dir(), f"dock-{v}.svg")))
        s.dark = True
        s.darkChanged.emit()
        with open(icon, encoding="utf-8") as f:
            self.assertIn("(dark)", f.read())
        b.dockTemp = False                                       # option off → plain icon, no state files
        b.settingsChanged.emit()
        with open(icon, encoding="utf-8") as f:
            self.assertNotIn("temperature", f.read())
        self.assertFalse(os.path.exists(os.path.join(dockicon.state_dir(), "dock-light.svg")))


if __name__ == "__main__":
    unittest.main()
