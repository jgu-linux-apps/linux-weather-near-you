"""The real QML window, offscreen, with a fake provider/locator: theme, language, units, animation
gating, close-to-tray without a tray host, chart geometry with gaps. Needs PySide6 + Qt Quick modules.

Run under an isolated session bus:  dbus-run-session -- python3 -m unittest tests.test_qml
"""
import json
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

try:
    from PySide6.QtCore import QEventLoop, QUrl
    from PySide6.QtGui import QWindow
    from PySide6.QtQml import QJSEngine, QQmlApplicationEngine
    from PySide6.QtQuick import QQuickWindow  # noqa: F401
    from PySide6.QtWidgets import QApplication
except ImportError:  # pragma: no cover
    QApplication = None

from test_backend import FakeLocator, FakeProvider  # noqa: E402

with open(os.path.join(HERE, "fixtures", "openmeteo_krakow.json"), encoding="utf-8") as _f:
    FIXTURE = json.load(_f)


@unittest.skipIf(QApplication is None, "PySide6 not installed")
class Window(unittest.TestCase):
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
        from weathernear.system import System
        self.provider = FakeProvider()
        self.locators = []
        # tests never use the network: the map's grid (81 points = 81 API calls) and radar are "offline"
        from weathernear import http as _http, maps as _maps
        self._real = (_maps.fetch_grid, _maps.radar_frames)

        def offline(*a, **k):
            raise _http.NetworkError("offline (test)")
        _maps.fetch_grid = offline
        _maps.radar_frames = offline

        def factory(fix, err):
            self.locators.append(FakeLocator(fix, err))
            return self.locators[-1]
        self.settings = Settings(os.path.join(self.tmp.name, "settings.json"))
        self.settings.data["location_consent"] = True        # answered "yes" (see Consent tests)
        self.b = Backend(settings=self.settings, cache=ForecastCache(os.path.join(self.tmp.name, "c")),
                         provider=self.provider, locator_factory=factory)
        self.system = System(ROOT)
        self.engine = QQmlApplicationEngine()
        self.engine.rootContext().setContextProperty("App", self.b)
        self.engine.rootContext().setContextProperty("System", self.system)
        self.engine.load(QUrl.fromLocalFile(os.path.join(ROOT, "qml", "Main.qml")))
        self.assertTrue(self.engine.rootObjects(), "Main.qml failed to load")
        self.win = self.engine.rootObjects()[0]
        self.system.watch(self.win)
        self.b.start()
        self.b.useCoordinates("49.299, 19.9489", "Zakopane")
        self.assertTrue(self.wait(lambda: self.b.view.get("hasData")))

    def tearDown(self):
        from weathernear import maps as _maps
        _maps.fetch_grid, _maps.radar_frames = self._real
        self.b.shutdown()
        self.b.setCloseToTray(False)
        self.win.hide()
        # destroy the QML side while App/System (Python objects) are still alive
        from PySide6.QtCore import QCoreApplication, QEvent
        self.engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.wait(lambda: False, 0.05)
        self.tmp.cleanup()
        os.environ.pop("WNY_HOME", None)

    def wait(self, cond, timeout=3.0):
        end = time.time() + timeout
        while time.time() < end:
            self.app.processEvents(QEventLoop.AllEvents, 30)
            if cond():
                return True
        return False

    def prop(self, name):
        return self.win.property(name)

    def test_theme_switch_live(self):
        self.b.setTheme("dark")
        self.assertTrue(self.wait(lambda: self.prop("isDark") is True))
        self.b.setTheme("light")
        self.assertTrue(self.wait(lambda: self.prop("isDark") is False))

    def test_language_switch_live(self):
        self.assertEqual(self.win.title(), "Pogoda Blisko Ciebie")
        self.b.setLanguage("en")
        self.assertTrue(self.wait(lambda: self.win.title() == "Linux Weather Near You"))
        self.assertEqual(self.b.view["hours"][0]["label"], "Now")

    def test_animations_follow_window_and_setting(self):
        self.assertTrue(self.wait(lambda: self.prop("animating") is True), "animations should run while visible")
        self.win.showMinimized()
        self.assertTrue(self.wait(lambda: self.prop("animating") is False), "minimized → stopped")
        self.win.showNormal()
        self.assertTrue(self.wait(lambda: self.prop("animating") is True))
        self.b.setAnimations(False)
        self.assertTrue(self.wait(lambda: self.prop("animating") is False), "switched off in Settings → stopped")
        self.win.hide()
        self.b.setAnimations(True)
        self.assertTrue(self.wait(lambda: self.prop("animating") is False), "hidden → stopped")

    def test_window_weather_effects_play_briefly(self):
        """Rain over the whole window plays a few seconds (replay) and fades; the hero card keeps
        rain only while it rains now."""
        from PySide6.QtCore import QMetaObject, QObject
        back = self.win.findChild(QObject, "sky")
        self.assertTrue(back.property("burst"))
        self.win.setProperty("devSky", "rain")
        self.assertTrue(self.wait(lambda: back.property("effects") == 1.0))
        self.assertTrue(back.property("particlesActive"))
        # move the burst's start back past hold + fade instead of waiting for it
        back.setProperty("burstStart", back.property("t") - back.property("burstHold") - back.property("burstFade") - 0.1)
        self.assertTrue(self.wait(lambda: back.property("effects") == 0))
        self.assertFalse(back.property("particlesActive"))
        self.assertFalse(self._find("rainLayer").property("visible"))
        QMetaObject.invokeMethod(back, "replay")
        self.assertTrue(self.wait(lambda: back.property("effects") == 1.0), "replay() brings the effects back")
        # the hero: with --sky its rain shows; with real data only when precipNow
        hero = self._find("heroSky")
        self.assertTrue(hero.property("precip"))
        self.assertFalse(hero.property("burst"))
        self.win.setProperty("devSky", "")
        self.assertTrue(self.wait(lambda: hero.property("precip") is False), "fixture: dry now")
        self.assertEqual(hero.property("effects"), 0)
        self.b.setAnimations(False)
        self.win.setProperty("devSky", "snow")
        self.assertTrue(self.wait(lambda: back.property("effects") == 0), "animations off: no window effects")

    def test_fog_banks_cover_the_view_and_loop(self):
        """Fog shows only for the fog sky, every bank covers the full width at any moment of its
        loop, and it stays (standing still) with animations off."""
        self.win.setProperty("devSky", "fog")
        self.b.setAnimations(False)
        for name in ("sky", "heroSky"):
            back = self._find(name)
            layer = self._find_item(back, "fogLayer")
            self.assertTrue(self.wait(lambda: layer.property("visible")))
            banks = self._find_all(layer, "fogBank")
            self.assertEqual(len(banks), 3)
            self.assertEqual(len({b.property("period") for b in banks}), 3, "different speeds")
            for bank in banks:
                w = bank.property("width")
                self.assertGreaterEqual(w, layer.property("width"), "two copies must always cover the view")
                self.assertTrue(-w <= bank.property("x") <= 0)
                imgs = self._find_all(bank, "fogCopy")
                self.assertEqual([i.property("x") for i in imgs], [0, w])
                for i in imgs:
                    self.assertTrue(self.wait(lambda: i.property("implicitWidth") == 1024))
                if name == "heroSky":        # the card clips square: nothing may reach its round corners
                    self.assertGreaterEqual(bank.property("y"), 0)
                    self.assertLessEqual(bank.property("y") + bank.property("height"), layer.property("height"))
        self.win.setProperty("devSky", "clouds")
        self.assertTrue(self.wait(lambda: not layer.property("visible")))

    def test_fog_pictures_have_no_edges(self):
        """The fog pictures fade out at the top and bottom and their left and right edges meet."""
        from PySide6.QtGui import QImage
        for name in ("fog-far", "fog-near", "fog-wisp"):
            img = QImage(os.path.join(ROOT, "icons", "sky", name + ".png"))
            self.assertFalse(img.isNull(), name)
            w, h = img.width(), img.height()

            def alpha(x, y):
                return img.pixelColor(x, y).alpha()
            for x in range(0, w, 16):
                self.assertLessEqual(max(alpha(x, 0), alpha(x, h - 1)), 2, name)
            for y in range(0, h, 4):
                self.assertLessEqual(abs(alpha(0, y) - alpha(w - 1, y)), 4, name)

    def test_close_to_tray_without_tray_keeps_window(self):
        self.system.trayAvailable = lambda: False          # no StatusNotifier host (as here, isolated bus)
        self.b.setCloseToTray(True)
        self.win.close()
        self.wait(lambda: False, 0.3)
        self.assertTrue(self.win.isVisible(), "the window must not vanish without a way back")
        popup = self.win.findChild(object, "trayMissing") or self._find("trayMissing")
        self.assertIsNotNone(popup)
        self.assertTrue(popup.property("opened"))

    def test_tiles_page_with_arrows(self):
        box = self._find("tilesBox")
        self.assertIsNotNone(box)
        self.assertEqual(box.property("row"), 0)
        self.assertEqual(box.property("maxRow"), 2)            # 7 tiles (Moon spans 2 columns), 2 rows in view
        from PySide6.QtCore import QMetaObject, Q_ARG
        self.assertIsNone(self._find("moonSky"))                # the Moon is on the last page only
        for _ in range(3):
            QMetaObject.invokeMethod(box, "go", Q_ARG("QVariant", 1))
        self.assertEqual(box.property("row"), 2)                # stops at the last page
        self.assertTrue(self.wait(lambda: self._find("moonSky") is not None))
        sky = self._find("moonSky")
        self.assertTrue(sky.property("visible"))
        moon = self.b.view["moon"]
        self.assertEqual(len(moon["strip"]), 8)
        self.assertTrue(0 <= moon["frame"] < 30)
        self.assertFalse(moon["mirror"])                         # Zakopane: northern hemisphere
        src = sky.property("strip")
        self.assertEqual(len(src), 8)
        QMetaObject.invokeMethod(box, "go", Q_ARG("QVariant", -2))
        self.assertEqual(box.property("row"), 0)

    def test_moon_tile_opens_big_view(self):
        from PySide6.QtCore import QMetaObject, Q_ARG
        box = self._find("tilesBox")
        for _ in range(2):
            QMetaObject.invokeMethod(box, "go", Q_ARG("QVariant", 1))
        dlg = self._find("moonDialog")
        self.assertIsNotNone(dlg)
        self.assertFalse(dlg.property("opened"))
        self.win.setProperty("devDialog", "moon")           # same path as the tile's openMoon()
        self.assertTrue(self.wait(lambda: dlg.property("opened")))
        img = self._find("moonDialogImage")
        self.assertTrue(img.property("source").toString().endswith(".png"))
        self.assertEqual(len(self.b.view["moon"]["next"]), 4)
        self.assertEqual(len(self.b.view["moon"]["strip14"]), 14)

    def _qwin(self):
        import shiboken6
        from PySide6.QtQuick import QQuickWindow
        return shiboken6.wrapInstance(shiboken6.getCppPointer(self.win)[0], QQuickWindow)

    def _click(self, item, x, y):
        """A real left click at (x, y) in the item's coordinates (above it when y < 0)."""
        from PySide6.QtCore import QEvent, QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtWidgets import QApplication
        qw = self._qwin()
        p = item.mapToScene(QPointF(x, y))
        for t, bs in ((QEvent.MouseButtonPress, Qt.LeftButton), (QEvent.MouseButtonRelease, Qt.NoButton)):
            QApplication.sendEvent(qw, QMouseEvent(t, p, qw.mapToGlobal(p), Qt.LeftButton, bs, Qt.NoModifier))
        self.wait(lambda: False, 0.3)

    def _wheel(self, item, dy, fx=0.5, fy=0.5):
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtWidgets import QApplication
        qw = self._qwin()
        p = item.mapToScene(QPointF(item.width() * fx, item.height() * fy))
        QApplication.sendEvent(qw, QWheelEvent(p, qw.mapToGlobal(p), QPoint(0, 0), QPoint(0, dy), Qt.NoButton,
                                               Qt.NoModifier, Qt.NoScrollPhase, False))
        self.wait(lambda: False, 0.1)

    def test_mouse_wheel_pages_tiles(self):
        box = self._find("tilesBox")
        self.win.resize(1320, 860)
        self.wait(lambda: False, 0.3)
        self._wheel(box, -120)                                  # one notch down = next page
        self.assertEqual(box.property("row"), 1)
        for _ in range(5):                                      # touchpad: small deltas add up to one page
            self._wheel(box, 24)
        self.assertEqual(box.property("row"), 0)
        self._wheel(box, -120, fx=0.25, fy=0.25)                # over a tile
        self.assertEqual(box.property("row"), 1)
        self._wheel(box, -120, fx=1.0 - 10 / box.width())       # over the ▲ ● ▼ column
        self.assertEqual(box.property("row"), 2)

    def test_click_on_moon_arc_opens_big_view(self):
        from PySide6.QtCore import QMetaObject, Q_ARG
        self.win.resize(1320, 860)
        box = self._find("tilesBox")
        for _ in range(3):
            QMetaObject.invokeMethod(box, "go", Q_ARG("QVariant", 1))
        self.assertTrue(self.wait(lambda: self._find("moonSky") is not None))
        sky = self._find("moonSky")
        dlg = self._find("moonDialog")
        self.wait(lambda: False, 0.5)
        # the Moon on its arc is drawn above the tile's chart area: clicking it must open the view
        self._click(sky, sky.width() * 0.75, -20)
        self.assertTrue(self.wait(lambda: dlg.property("opened")), "click on the Moon tile did nothing")

    def test_map_page_opens(self):
        mv = self._find("mapView")
        self.assertIsNotNone(mv)
        self.win.setProperty("page", "map")
        self.wait(lambda: False, 0.2)
        mv.setProperty("mapLayer", "wind")
        self.assertEqual(mv.property("mapLayer"), "wind")
        self.win.setProperty("page", "storm")                   # the Storms tab is the map on its storm layer
        self.wait(lambda: False, 0.1)
        self.assertEqual(mv.property("mapLayer"), "storm")
        mv.setProperty("mapLayer", "temp")
        self.assertEqual(self.win.property("page"), "map")

    def test_moon_moves_along_its_arc(self):
        """The Moon on the big view's arc follows the time (the view is rebuilt every minute) and,
        once today's pass is over, waits at the setting end, not at the rise."""
        import datetime as dt
        from zoneinfo import ZoneInfo
        from weathernear import present
        self.win.setProperty("devDialog", "moon")
        self.assertTrue(self.wait(lambda: self._find("moonDialog").property("opened")))
        real = present.present_forecast
        tz = ZoneInfo("Europe/Warsaw")
        xs = []
        try:
            for h in (12, 15, 17, 21):
                now = dt.datetime(2026, 12, 12, h, tzinfo=tz).timestamp()
                present.present_forecast = lambda *a, _n=now, **k: real(*a, **{**k, "now": _n})
                self.b._rebuild()
                self.wait(lambda: False, 0.1)
                img = self._find("moonOnArc")
                xs.append((img.property("x"), img.property("opacity")))
        finally:
            present.present_forecast = real
        self.assertTrue(xs[0][0] < xs[1][0] < xs[2][0], xs)     # Zakopane: up ~10–18 h, moving right
        self.assertEqual(xs[2][1], 1)
        self.assertGreater(xs[3][0], xs[2][0], "after moonset the Moon belongs at the setting end")
        self.assertLess(xs[3][1], 1)                             # dimmed: below the horizon

    def _find(self, name):
        from PySide6.QtCore import QObject
        return self.win.findChild(QObject, name) or self._find_item(self.win.contentItem(), name)

    def _find_item(self, item, name):
        """Items made by a Repeater have a visual parent only, so findChild() cannot see them."""
        for ch in item.childItems():
            if ch.objectName() == name:
                return ch
            hit = self._find_item(ch, name)
            if hit is not None:
                return hit
        return None

    def _find_all(self, item, name, out=None):
        out = [] if out is None else out
        for ch in item.childItems():
            if ch.objectName() == name:
                out.append(ch)
            self._find_all(ch, name, out)
        return out

    def test_day_names_do_not_cover_hours(self):
        """48 h chart: "Jutro, 13 gru" sits in its own row, never on top of an hour label ("00")."""
        from PySide6.QtCore import QRectF
        self.win.setProperty("page", "h48")
        self.wait(lambda: False, 0.3)

        def rects(name):
            items = [i for i in self._find_all(self.win.contentItem(), name)
                     if i.isVisible() and i.parentItem() is not None and i.parentItem().isVisible()]
            return [i.mapRectToScene(QRectF(0, 0, i.width(), i.height())) for i in items]
        days, hours = rects("dayLabel"), rects("hourLabel")
        self.assertTrue(days, "no day names on the 48 h chart")
        now = rects("nowLabel")
        self.assertEqual(len(now), 1, "one \"Teraz\" label on the 48 h chart")
        for d in days:                      # "Teraz", "Jutro", "poniedziałek" share one row
            self.assertEqual(d.top(), now[0].top())
            self.assertFalse(d.intersects(now[0]))
        days = days + now
        self.assertTrue(hours)
        for d in days:
            for h in hours:
                self.assertFalse(d.intersects(h), f"day name {d} covers hour label {h}")

    def _visible_switches(self):
        return [i for i in self._find_all(self.win.contentItem(), "precipSwitch") if self._shown(i)]

    def _shown(self, item):
        while item is not None:
            if not item.isVisible() or item.opacity() < 0.5:     # pages are faded in/out by opacity
                return False
            item = item.parentItem()
        return True

    def test_rain_snow_switch_is_one_state(self):
        """A–D: the switch on Now (Precipitation tile), 48 h, 14 days and the map all show App.precipMode;
        a click on the tile's switch flips it everywhere and does not open the map."""
        self.b.setPrecipMode("rain")
        self.win.setProperty("page", "now")
        self.wait(lambda: False, 0.3)
        tile_sw = self._visible_switches()
        self.assertEqual(len(tile_sw), 1, "the Precipitation tile has the switch")
        snow_btn = [i for i in self._find_all(tile_sw[0], "precipSwitch_snow")][0]
        self._click(snow_btn, snow_btn.width() / 2, snow_btn.height() / 2)
        self.assertEqual(self.b.precipMode, "snow")
        self.assertEqual(self.win.property("page"), "now")      # the tile's own tap (open the map) did not fire
        for page in ("h48", "d14", "map"):
            self.win.setProperty("page", page)
            self.wait(lambda: False, 0.3)
            sws = self._visible_switches()
            self.assertTrue(sws, f"no rain/snow switch on {page}")
            self.assertTrue(all(sw.property("snow") for sw in sws), page)
        mv = self._find("mapView")
        mv.setProperty("mapLayer", "precip")
        self.assertEqual(mv.property("fieldLayer"), "snow")
        self.assertFalse(mv.property("radarOn"))                 # the radar is rain only
        self.win.setProperty("page", "h48")
        self.wait(lambda: False, 0.3)
        rain_btn = [i for i in self._find_all(self._visible_switches()[0], "precipSwitch_rain")][0]
        self._click(rain_btn, rain_btn.width() / 2, rain_btn.height() / 2)
        self.assertEqual(self.b.precipMode, "rain")
        self.assertEqual(mv.property("fieldLayer"), "precip")

    def test_location_question_after_no(self):
        """No → the place stays; "My location" asks again; the Aurora question's yes starts GeoClue."""
        self.b.setLocationConsent(False)
        dlg = self._find("consentDialog")
        self.assertFalse(dlg.property("opened"))
        started = len(self.locators)
        self.b.relocate()
        self.assertTrue(self.wait(lambda: dlg.property("opened")))
        title = self._find("consentTitle")
        self.assertEqual(title.property("text"), "Pokazać pogodę tam, gdzie jesteś?")
        allow = self._find("consentAllow")
        self._click(allow, allow.property("width") / 2, allow.property("height") / 2)
        self.assertTrue(self.wait(lambda: not dlg.property("visible")))
        self.assertEqual(self.b.locationConsent, "yes")
        self.assertGreater(sum(l.started for l in self.locators), 0)
        self.assertGreaterEqual(len(self.locators), started)

    def test_map_never_shows_negative_zero(self):
        from PySide6.QtCore import QMetaObject, Q_ARG, Q_RETURN_ARG
        mv = self._find("mapView")

        def fmt(layer, v):
            return QMetaObject.invokeMethod(mv, "fmt", Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", layer), Q_ARG("QVariant", v))
        self.assertEqual(fmt("temp", -0.3), "0°")
        self.assertEqual(fmt("temp", -0.6), "−1°")
        self.assertEqual(fmt("temp", 2.4), "2°")
        self.assertEqual(fmt("wind", -0.2), "0 km/h")
        self.assertEqual(fmt("precip", 1.25), "1,3 mm")

    def test_mouse_wheel_zooms_the_map(self):
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QGuiApplication, QWheelEvent
        self.win.setProperty("page", "map")
        mv = self._find("mapView")
        self.assertTrue(self.wait(lambda: mv.property("visible")))
        mv.setProperty("span", 5.0)
        pos = QPointF(self.win.width() / 2, self.win.height() / 2)

        def wheel(dy):
            ev = QWheelEvent(pos, self.win.mapToGlobal(pos), QPoint(), QPoint(0, dy), Qt.MouseButton.NoButton,
                             Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
            QGuiApplication.sendEvent(self.win, ev)
        wheel(120)                                               # one notch up: closer
        self.assertEqual(mv.property("span"), 2.5)
        wheel(120)                                               # right after: ignored (one step at a time)
        self.assertEqual(mv.property("span"), 2.5)
        self.wait(lambda: False, 0.6)
        for _ in range(3):                                       # touchpad: small deltas add up to one notch
            wheel(-40)
        self.assertEqual(mv.property("span"), 5.0)
        self.wait(lambda: False, 0.6)
        wheel(-120)
        self.assertEqual(mv.property("span"), 10.0)

    def test_about_and_settings_dialog(self):
        self.win.setProperty("devDialog", "about")
        dlg = self._find("settingsDialog")
        self.assertTrue(self.wait(lambda: dlg.property("opened")))
        from PySide6.QtCore import QObject
        title = [o for o in dlg.findChildren(QObject, "dialogTitle")]
        self.assertTrue(title and title[0].property("text") == "Linux Weather Near You")
        # centred in the window
        self.assertAlmostEqual(dlg.property("x") + dlg.property("width") / 2, self.win.width() / 2, delta=2)
        dlg.setProperty("about", False)
        self.assertTrue(self.wait(lambda: title[0].property("text") == "Ustawienia"))

    def test_main_menu_is_aurora_and_nothing_elided(self):
        self.win.setProperty("devDialog", "menu")
        menu = self._find("mainMenu")
        self.assertTrue(self.wait(lambda: menu.property("opened")))
        from PySide6.QtCore import QMetaObject, Q_ARG, Q_RETURN_ARG
        from PySide6.QtQuick import QQuickItem
        n = menu.property("count")
        self.assertEqual(n, 9)                                   # 7 items + 2 separators
        width = menu.property("width")
        for i in range(n):
            it = QMetaObject.invokeMethod(menu, "itemAt", Q_RETURN_ARG(QQuickItem), Q_ARG(int, i))
            # every row fits: the menu is as wide as its widest item (no "Ustal lokalizację ponow…")
            self.assertLessEqual(it.property("implicitWidth") + 12, width + 0.5)
        # opens leftwards from the ☰ button (its right edge under the button, not off the window)
        self.assertLess(menu.property("x"), 0)
        menu.setProperty("visible", False)
        self.win.setProperty("devDialog", "")

    def test_views_and_units(self):
        for page in ("h48", "d14", "now"):
            self.win.setProperty("page", page)
            self.wait(lambda: False, 0.2)
        self.b.setTempUnit("f")
        self.b.setWindUnit("mph")
        self.wait(lambda: False, 0.2)
        self.assertEqual(self.b.view["units"]["temp"], "°F")
        img = self.win.grabWindow()
        self.assertFalse(img.isNull())


@unittest.skipIf(QApplication is None, "PySide6 not installed")
class ChartGeometry(unittest.TestCase):
    """qml/components/charts.js in a plain JS engine: gaps for missing values, no made-up points."""

    @classmethod
    def setUpClass(cls):
        import qtapp
        cls.app = qtapp.app()
        cls.js = QJSEngine()
        with open(os.path.join(ROOT, "qml", "components", "charts.js"), encoding="utf-8") as f:
            r = cls.js.evaluate(f.read().replace(".pragma library", ""))
        assert not r.isError(), r.toString()

    def ev(self, expr):
        v = self.js.evaluate(expr)
        self.assertFalse(v.isError(), v.toString())
        return v.toVariant()

    def test_gap_splits_line(self):
        d = self.ev("line([1,2,null,4,5,6], i=>i*10, v=>100-v*10)")
        self.assertEqual(d.count("M"), 2)                 # two segments, nothing drawn across the gap
        self.assertNotIn("20.0", d.split("M")[1])         # x=20 (the missing value) is never used

    def test_all_missing(self):
        self.assertEqual(self.ev("line([null,null,undefined], i=>i, v=>v)"), "")
        self.assertEqual(self.ev("bars([null,0,null], i=>i, v=>v, 10, 2)"), "")
        self.assertTrue(self.ev("range([[null,null]],0,1)")["empty"])

    def test_monotone_curve_stays_within_values(self):
        d = self.ev("line([0,10,10,0], i=>i*10, v=>100-v)")
        ys = [float(t) for t in d.replace("M", " ").replace("C", " ").split()[1::2]]
        self.assertGreaterEqual(min(ys), 90 - 1e-6)         # never above the highest value (y=90)
        self.assertLessEqual(max(ys), 100 + 1e-6)

    def test_ticks(self):
        self.assertEqual(self.ev("ticks(-3.2, 7.9, 5)"), [-2, 0, 2, 4, 6])

    def test_first_bar_starts_at_the_now_line(self):
        """0.1.19: the first bar does not stick out left of the first point (where the lines start)."""
        d = self.ev("bars([0.5, 1, 0], i => 10 + i * 20, v => 100 - v * 10, 100, 10, 10)")
        xs = [float(t[1:]) for t in d.split() if t[0] in "ML"]
        self.assertEqual(min(xs), 10.0)                     # cut at minX: the half right of the line
        self.assertIn("M25.0 100.0", d)                      # the next bar keeps its full width (25–35)
        full = self.ev("bars([0.5], i => 10, v => 50, 100, 10)")
        self.assertIn("M5.0 100.0", full)                    # without minX: centred as before


@unittest.skipIf(QApplication is None, "PySide6 not installed")
class TrayMenu(unittest.TestCase):
    """Quit / Show from the tray menu reach the app (Qt fallback; the Ayatana one is checked by hand)."""

    def test_qt_menu_actions(self):
        import qtapp
        qtapp.app()
        from weathernear.backend import Backend
        from weathernear.cache import ForecastCache
        from weathernear.config import Settings
        from weathernear.tray import Tray
        with tempfile.TemporaryDirectory() as d:
            b = Backend(settings=Settings(os.path.join(d, "s.json")), cache=ForecastCache(d),
                        provider=FakeProvider(), locator_factory=lambda f, e: FakeLocator(f, e))
            tray = Tray(b, prefer_ayatana=False)
            self.assertEqual(tray.kind, "qt")
            got = []
            tray.quitRequested.connect(lambda: got.append("quit"))
            tray.showWindow.connect(lambda: got.append("show"))
            impl = tray.impl
            b.setLanguage("en")                       # menu is updated in place, never re-created
            self.assertIs(tray.impl, impl)
            self.assertEqual(impl.a_quit.text(), "Quit")
            self.assertEqual(impl.sub_days[3].title(), "Forecast: 3 days")
            self.assertEqual(len(impl.day_rows[7]), 7)
            impl.a_show.trigger()
            impl.a_quit.trigger()
            self.assertEqual(got, ["show", "quit"])
            # "Desktop widget": hidden without the GNOME Shell extension, a check item with it
            self.assertEqual(impl.a_widget.text(), "Desktop widget")
            self.assertFalse(impl.a_widget.isVisible())
            impl.set_widget(True, True)
            self.assertTrue(impl.a_widget.isVisible())
            self.assertTrue(impl.a_widget.isChecked())
            asked = []
            tray.widget.set_enabled = asked.append
            impl.a_widget.trigger()                   # the user unticks it
            self.assertEqual(asked, [False])
            impl.set_widget(True, True)               # the shell's answer, not a click: no new call
            self.assertEqual(asked, [False])
            tray.hide()
            b.shutdown()


@unittest.skipIf(QApplication is None, "PySide6 not installed")
class TrayIcon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import qtapp
        cls.app = qtapp.app()
        from PySide6.QtGui import QFontDatabase
        QFontDatabase.addApplicationFont(os.path.join(ROOT, "fonts", "Outfit-wght.ttf"))

    def test_icon_has_digits(self):
        from weathernear.tray import render_icon
        for size in (16, 22, 32):
            img = render_icon("−12", "snow", size).toImage()
            opaque = sum(1 for x in range(size) for y in range(size) if img.pixelColor(x, y).alpha() > 128)
            self.assertGreater(opaque, size * size * 0.15, size)   # digits cover a good part of the icon

    def test_no_data_no_number(self):
        from weathernear.tray import render_icon
        img = render_icon(None, None, 22).toImage()
        self.assertTrue(all(img.pixelColor(x, y).alpha() == 0 for x in range(22) for y in range(22)))


if __name__ == "__main__":
    unittest.main()
