"""Desktop widget snapshot (weathernear/widget.py): no Qt needed except the last test."""
import copy
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from weathernear import present, strings, widget  # noqa: E402
from weathernear.providers import openmeteo  # noqa: E402

with open(os.path.join(HERE, "fixtures", "openmeteo_krakow.json"), encoding="utf-8") as _f:
    FIXTURE = json.load(_f)
LAT, LON = 50.0614, 19.9366
FETCHED = FIXTURE["current"]["time"]


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def view(lang="pl", units=None, now=FETCHED + 300):
    fc = openmeteo.parse(copy.deepcopy(FIXTURE), LAT, LON, fetched_at=FETCHED)
    return present.present_forecast(fc, None, lang, now=now, units=units)


class Snapshot(unittest.TestCase):
    def test_shape(self):
        s = widget.build(view(), "Kraków", "pl")
        self.assertEqual(s["format"], widget.FORMAT)
        self.assertEqual(s["place"], "Kraków")
        self.assertEqual(s["fetched"], FETCHED)
        self.assertEqual(len(s["hours"]), widget.HOURS)
        self.assertEqual(len(s["days"]), widget.DAYS)
        self.assertTrue(os.path.isdir(s["iconDir"]))
        cur = s["current"]
        self.assertIsInstance(cur["temp"], float)
        self.assertIsInstance(cur["feels"], float)
        self.assertIsNotNone(cur["hi"])
        self.assertTrue(os.path.isfile(os.path.join(s["iconDir"], cur["icon"] + ".svg")), cur["icon"])
        for d in s["days"]:
            self.assertRegex(d["date"], r"^\d{4}-\d\d-\d\d$")
            self.assertIn(d["dayShort"], strings.DAYS_SHORT["pl"])
            self.assertLessEqual(d["lo"], d["hi"])
            self.assertTrue(os.path.isfile(os.path.join(s["iconDir"], d["icon"] + ".svg")), d["icon"])
        times = [h["time"] for h in s["hours"]]
        self.assertEqual(times, sorted(times))
        self.assertEqual(s["hours"][1]["time"] - s["hours"][0]["time"], 3600)

    def test_no_coordinates(self):
        """Privacy: the widget never needs the position, so it is not in the file."""
        text = json.dumps(widget.build(view(), "Kraków", "pl"))
        for v in (LAT, LON, round(LAT, 2), round(LON, 2), FIXTURE["latitude"], FIXTURE["longitude"]):
            self.assertNotIn(str(v), text)
        self.assertNotIn("lat", json.loads(text))
        self.assertNotIn("lon", json.loads(text))

    def test_strings_and_units_follow_settings(self):
        pl = widget.build(view("pl"), "Kraków", "pl")
        en = widget.build(view("en", present.Units("f", "mph")), "Kraków", "en")
        self.assertEqual(pl["strings"]["today"], "Dziś")
        self.assertEqual(en["strings"]["today"], "Today")
        self.assertIn("{age}", pl["strings"]["stale"])
        self.assertEqual(set(pl["strings"]), set(en["strings"]))
        self.assertEqual(en["units"]["wind"], "mph")
        self.assertGreater(en["current"]["temp"], pl["current"]["temp"])   # °F > °C at Kraków in December
        self.assertIn(en["days"][0]["dayShort"], strings.DAYS_SHORT["en"])

    def test_no_data(self):
        self.assertIsNone(widget.build(None, "x"))
        self.assertIsNone(widget.build({}, "x"))


class WriterTest(unittest.TestCase):
    def test_writes_only_on_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "sub", "widget.json")
            w = widget.Writer(p)
            self.assertTrue(w.update(view(), "Kraków"))
            self.assertEqual(load(p)["place"], "Kraków")
            mtime = os.stat(p).st_mtime_ns
            self.assertFalse(w.update(view(), "Kraków"))                  # same content: no write
            self.assertEqual(os.stat(p).st_mtime_ns, mtime)
            self.assertTrue(w.update(view(), "Nowy Targ"))
            self.assertFalse(w.update(None, "Nowy Targ"))                  # no data: keep the last file
            self.assertEqual(load(p)["place"], "Nowy Targ")
            self.assertEqual([f for f in os.listdir(os.path.dirname(p))], ["widget.json"])   # no temp left


try:
    from PySide6.QtCore import QCoreApplication
except ImportError:  # pragma: no cover
    QCoreApplication = None


@unittest.skipIf(QCoreApplication is None, "PySide6 not installed")
class BackendWrites(unittest.TestCase):
    def test_backend_writes_snapshot_after_fetch(self):
        import test_backend
        t = test_backend.BackendFlow("test_precip_mode_auto_and_by_hand")
        test_backend.BackendFlow.setUpClass()
        t.setUp()
        try:
            t.b.start()
            t.b.useCoordinates("49.299, 19.9489", "Zakopane")
            self.assertTrue(t.wait(lambda: t.b.view.get("hasData")))
            p = os.path.join(os.environ["WNY_HOME"], "xdg_cache_home", "linux-weather-near-you", "widget.json")
            self.assertTrue(t.wait(lambda: os.path.exists(p)), os.listdir(os.environ["WNY_HOME"]))
            snap = load(p)
            self.assertEqual(snap["place"], "Zakopane")
            self.assertNotIn("49.299", json.dumps(snap))
        finally:
            t.tearDown()


class ExtensionLogic(unittest.TestCase):
    """The GNOME Shell extension's pure logic on a real snapshot (needs gjs; skipped without it)."""

    @unittest.skipIf(not __import__("shutil").which("gjs"), "gjs not installed")
    def test_gjs(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "widget.json")
            widget.Writer(p).update(view(), "Kraków", "pl")
            js = os.path.join(HERE, "test-widget-extension.js")
            r = subprocess.run(["gjs", "-m", js, p], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(" passed, 0 failed", r.stdout)


if __name__ == "__main__":
    unittest.main()
