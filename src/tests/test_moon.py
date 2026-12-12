"""The Moon: phase events, illumination, position, rise/set and the tile's view model.
Reference values: Meeus, Astronomical Algorithms (2nd ed.) examples 47.a, 48.a, 49.a, 49.b, and
well-known phase times (the 2024-04-08 total solar eclipse new moon). No network, no Qt."""
import datetime as dt
import os
import sys
import unittest
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from weathernear import moon  # noqa: E402
from weathernear.present import present_moon  # noqa: E402

UTC = dt.timezone.utc
WAW = ZoneInfo("Europe/Warsaw")
ICONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "icons", "moon")


def ts(*a):
    return dt.datetime(*a, tzinfo=UTC).timestamp()


class Phases(unittest.TestCase):
    def test_meeus_new_moon_1977(self):                     # example 49.a
        self.assertAlmostEqual(moon.phase_jde(-283), 2443192.65118, places=4)

    def test_meeus_last_quarter_2044(self):                 # example 49.b
        self.assertAlmostEqual(moon.phase_jde(544.75), 2467636.49186, places=4)

    def test_known_2024_april(self):
        ev = dict((q, t) for t, q in moon.events(ts(2024, 4, 1), ts(2024, 5, 1)))
        self.assertLess(abs(ev[moon.NEW] - ts(2024, 4, 8, 18, 21)), 90)     # eclipse new moon
        self.assertLess(abs(ev[moon.FULL] - ts(2024, 4, 23, 23, 49)), 90)

    def test_events_in_order_and_alternating(self):
        ev = moon.events(ts(2026, 1, 1), ts(2027, 1, 1))
        self.assertGreaterEqual(len(ev), 48)
        kinds = [q for _, q in ev]
        for a, b in zip(kinds, kinds[1:]):
            self.assertAlmostEqual((b - a) % 1, 0.25)
        times = [t for t, _ in ev]
        self.assertEqual(times, sorted(times))

    def test_age_and_frame(self):
        new = [t for t, q in moon.events(ts(2026, 12, 1), ts(2027, 1, 1)) if q == moon.NEW][0]
        full = [t for t, q in moon.events(ts(2026, 12, 1), ts(2027, 1, 1)) if q == moon.FULL][0]
        self.assertAlmostEqual(moon.age_fraction(new + 1), 0, places=3)
        self.assertAlmostEqual(moon.age_fraction(full), 0.5, places=6)
        self.assertEqual(moon.frame(new + 60), 0)
        self.assertEqual(moon.frame(full), moon.FRAMES // 2)
        self.assertGreater(moon.frame(full + 5 * 86400), moon.FRAMES // 2)


class Position(unittest.TestCase):
    def test_meeus_ecliptic_1992(self):                     # example 47.a, low-precision series
        t = moon.unix(2448724.5) - moon.DELTA_T
        lam, beta, par = moon.ecliptic(t)
        self.assertAlmostEqual(lam, 133.162655, delta=0.3)
        self.assertAlmostEqual(beta, -3.229126, delta=0.3)
        self.assertAlmostEqual(par, 0.991990, delta=0.01)

    def test_meeus_illumination_1992(self):                 # example 48.a
        t = moon.unix(2448724.5) - moon.DELTA_T
        self.assertAlmostEqual(moon.illumination(t), 0.6786, delta=0.005)

    def test_illumination_extremes(self):
        ev = moon.events(ts(2026, 12, 1), ts(2027, 1, 1))
        for t, q in ev:
            if q == moon.FULL:
                self.assertGreater(moon.illumination(t), 0.99)
            if q == moon.NEW:
                self.assertLess(moon.illumination(t), 0.01)
            if q in (moon.FIRST, moon.LAST):
                self.assertAlmostEqual(moon.illumination(t), 0.5, delta=0.02)

    def test_rise_set_alternate_and_drift(self):
        ev = moon.rise_set(ts(2026, 12, 1), ts(2026, 12, 11), 50.06, 19.94)       # Kraków
        kinds = [k for _, k in ev]
        for a, b in zip(kinds, kinds[1:]):
            self.assertNotEqual(a, b)
        rises = [t for t, k in ev if k == "rise"]
        gaps = [(b - a) / 3600 for a, b in zip(rises, rises[1:])]
        for g in gaps:                                      # the Moon rises ~50 min later each day
            self.assertTrue(24.2 < g < 25.5, g)
        for t, _ in ev:                                     # at the event the limb is on the horizon
            alt, h0 = moon.altitude(t, 50.06, 19.94)
            self.assertAlmostEqual(alt, h0, delta=0.01)

    def test_sky_progress(self):
        now = ts(2026, 12, 6, 9)
        s = moon.sky(now, 50.06, 19.94)
        if s["up"]:
            self.assertTrue(s["rise"] <= now < s["set"])
            self.assertTrue(0 <= s["progress"] <= 1)
        else:
            self.assertEqual(s["progress"], -1)
            self.assertTrue(now < s["rise"] < s["set"])

    def test_polar_night_has_no_crash(self):
        s = moon.sky(ts(2026, 12, 24, 12), 89.5, 0)          # near the pole: circumpolar or never up
        self.assertIn(s["up"], (True, False))


class TileView(unittest.TestCase):
    def test_waning_crescent_today(self):
        m = present_moon(ts(2026, 12, 6, 11), 50.06, 19.94, WAW, "pl")
        self.assertEqual(m["phase"], "Ubywający sierp")
        self.assertEqual(m["soon"], "nów za 3 dni")
        self.assertEqual(m["pct"], "6")
        self.assertEqual(len(m["strip"]), 8)
        self.assertEqual(m["strip"][0]["label"], "Dziś")
        self.assertFalse(m["mirror"])
        self.assertEqual(len(m["strip14"]), 14)
        self.assertEqual([x["name"] for x in m["next"]], ["Nów", "Pierwsza kwadra", "Pełnia", "Ostatnia kwadra"])
        self.assertEqual(m["next"][0]["when"], "Śr 9 gru · 01:51")
        self.assertEqual(m["age"], "27,2 dnia")
        self.assertTrue(356000 < int(m["distance"].replace("\u202f", "").split()[0]) < 407000)

    def test_full_moon_day_named_full(self):
        m = present_moon(ts(2026, 12, 24, 9), 50.06, 19.94, WAW, "en")
        self.assertEqual(m["phase"], "Full moon")
        self.assertEqual(m["soon"], "full moon today at 02:28")
        self.assertEqual(m["frame"], 15)

    def test_southern_hemisphere_mirrors(self):
        m = present_moon(ts(2026, 12, 6, 11), -33.87, 151.21, ZoneInfo("Australia/Sydney"), "en")
        self.assertTrue(m["mirror"])

    def test_arc_keeps_todays_pass_after_moonset(self):
        """Kraków, 12 Dec 2026: up 10:14–18:33. After the set the "today" arc must keep today's
        times with the Moon at its setting end, not jump to tomorrow's times (which read as
        "still up, sets at 19:44") with the Moon parked at the rise."""
        at = lambda h: dt.datetime(2026, 12, 12, h, tzinfo=WAW).timestamp()  # noqa: E731
        before = present_moon(at(8), 50.06, 19.94, WAW, "pl")
        self.assertEqual((before["up"], before["gone"], before["rise"], before["set"]), (False, False, "10:14", "18:33"))
        self.assertEqual(before["where"], "pod horyzontem")
        p = [present_moon(at(h), 50.06, 19.94, WAW, "pl")["progress"] for h in (11, 13, 15, 17, 18)]
        self.assertEqual(p, sorted(p))                       # it moves along the arc during the day
        self.assertTrue(0 < p[0] < 0.15 and 0.85 < p[-1] < 1, p)
        after = present_moon(at(19), 50.06, 19.94, WAW, "pl")
        self.assertFalse(after["up"])
        self.assertTrue(after["gone"])
        self.assertEqual((after["rise"], after["set"]), ("10:14", "18:33"))
        self.assertEqual(after["where"], "zaszedł · wschód jutro 10:36")
        en = present_moon(at(23), 50.06, 19.94, WAW, "en")
        self.assertEqual(en["where"], "has set · rises tomorrow 10:36")

    def test_set_after_midnight_says_tomorrow(self):
        """A Moon that rose this evening sets after midnight: its set time carries "jutro"."""
        m = None
        for d in range(1, 30):
            now = dt.datetime(2026, 12, d, 23, 30, tzinfo=WAW).timestamp()
            m = present_moon(now, 50.06, 19.94, WAW, "pl")
            if m["up"] and m["rise"][0].isdigit():
                break
        self.assertTrue(m["up"])
        self.assertTrue(m["set"].startswith("jutro "), m["set"])

    def test_every_frame_has_an_image(self):
        for i in range(moon.FRAMES):
            self.assertTrue(os.path.isfile(os.path.join(ICONS, f"moon-{i:02d}.png")), i)


if __name__ == "__main__":
    unittest.main()
