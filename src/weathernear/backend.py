"""The app's brain, exposed to QML as `App`.

Location → forecast → cache, all automatic:
  * on start: the cached forecast for the last point is shown at once, then refreshed;
  * GeoClue keeps reporting fixes; a move of more than 1 km fetches a new forecast;
  * a timer refreshes every 30 min; errors retry with a back-off (or Retry-After);
  * network work runs in worker threads, results come back through queued signals.
"""
import logging
import math
import time
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from . import alerts, geocoding, http, lightning, maps, notify, places_db, present, strings, widget
from .cache import ForecastCache
from .config import Settings
from .geo import distance_km, parse_coords, valid
from .location import Location
from .location.model import LOW_ACCURACY
from .providers import PRIMARY, PROVIDERS
from .updates import Updates
from .version import VERSION

log = logging.getLogger(__name__)

REFRESH_EVERY = 30 * 60 * 1000          # ms
MOVE_REFETCH_KM = 1.0                   # Open-Meteo grids are 1–11 km: smaller moves change nothing
REVERSE_MOVE_KM = 0.3
BACKOFF = [60, 120, 300, 600, 900]      # s, network errors
GEO_RETRY = [30, 120, 300, 900]         # s, GeoClue errors (service not starting, no answer)
API_RETRY = 900                         # s, API errors / invalid data
LIGHTNING_EVERY = 5 * 60 * 1000         # ms, EUMETSAT publishes a lightning picture every 5 minutes
LIGHTNING_QUIET = 3600                  # s without strikes nearby before a new lightning notification


class Backend(QObject):
    changed = Signal()                  # view data / status changed
    locationChanged = Signal()
    settingsChanged = Signal()
    searchChanged = Signal()
    busyChanged = Signal()
    _fetched = Signal(object)           # (point, forecast|None, error|None) from a worker
    _searched = Signal(object)
    _reversed = Signal(object)
    _nearby = Signal(object)
    mapChanged = Signal()
    _mapped = Signal(object)
    lightningChanged = Signal()
    consentRequested = Signal()         # QML opens the "use your location?" question
    precipModeChanged = Signal()        # the rain/snow switch (one state for the whole app)
    _lightning_done = Signal(object)

    def __init__(self, settings=None, cache=None, provider=None, locator_factory=None, parent=None,
                 lightning_monitor=None):
        super().__init__(parent)
        self.settings = settings or Settings()
        self.cache = cache or ForecastCache()
        self.provider = provider or PROVIDERS[PRIMARY]()
        self.pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="wny")
        self.loc = None
        self.loc_error = None
        self.locating = False
        self.forecast = None
        self.status = None              # (kind, detail) of the last failed fetch, None when fine
        self._busy = False
        self._last_fetch = {}           # point key → monotonic time of the last request
        self._failures = 0
        self._search = {"query": "", "results": [], "error": "", "busy": False}
        self._view = {}
        self.widget = widget.Writer()          # snapshot for the GNOME desktop widget
        self._precip_manual = None      # (mode, place + local date) picked by hand
        self._loc_view = {}
        self._fetched.connect(self._on_fetched)
        self._searched.connect(self._on_searched)
        self._reversed.connect(self._on_reversed)
        self._nearby.connect(self._on_nearby)
        self._mapped.connect(self._on_mapped)
        self._map = {"state": "idle"}
        self.map_grid = None                 # forecast grid used by the field image provider
        self._map_seq = 0
        self._last_fix = None           # last raw GeoClue fix, re-evaluated when places change
        self.lightning_monitor = lightning_monitor or lightning.Monitor()
        self._lightning = {"state": "idle", "cells": []}
        self._lightning_raw = None
        self._lightning_busy = False
        self._lightning_done.connect(self._on_lightning)
        self.lightning_timer = QTimer(self, interval=LIGHTNING_EVERY)
        self.lightning_timer.timeout.connect(self.refreshLightning)

        self.refresh_timer = QTimer(self, interval=REFRESH_EVERY)
        self.refresh_timer.timeout.connect(lambda: self.refresh(False))
        self.retry_timer = QTimer(self, singleShot=True)
        self.retry_timer.timeout.connect(lambda: self.refresh(True))
        self.tick = QTimer(self, interval=60 * 1000)        # roll "now" forward, re-check staleness
        self.tick.timeout.connect(self._rebuild)

        self._updates = Updates(self.settings, self.pool, self.t, self)

        self.locator = None
        self._locator_factory = locator_factory
        self._geo_failures = 0
        self.geo_retry = QTimer(self, singleShot=True)
        self.geo_retry.timeout.connect(self._retry_locator)

    # ---- start / stop --------------------------------------------------------------------
    def start(self):
        self.cache.prune()
        if self.settings.get("location_mode") == "place":
            self._use_place(self.settings.get("active_place"), fetch=False)
        elif not self._geo_allowed():
            self.loc_error = self._consent_error()        # no GeoClue until the person says yes
        else:
            last = self.settings.get("last_location")
            if isinstance(last, dict) and valid(last.get("lat"), last.get("lon")):
                self._last_fix = dict(last)
                self._apply_fix(dict(last), source="last")
            self._start_locator()
        if self.loc:
            self.forecast = self.cache.load(self.provider.id, self.loc.lat, self.loc.lon)
            self.refresh(True)
        self.refresh_timer.start()
        self.tick.start()
        self.lightning_timer.start()
        self.refreshLightning()
        self._updates.start()
        self._rebuild()

    def shutdown(self):
        self._updates.stop()
        if self.locator:
            self.locator.stop()
        self.pool.shutdown(wait=False, cancel_futures=True)

    # ---- location ------------------------------------------------------------------------
    def _geo_allowed(self):
        return self.settings.get("location_consent") is True

    def _consent_error(self):
        return "consent" if self.settings.get("location_consent") is None else "off"

    @Property(str, notify=settingsChanged)
    def locationConsent(self):
        """"ask" (not answered yet), "yes" or "no"."""
        c = self.settings.get("location_consent")
        return "ask" if c is None else "yes" if c else "no"

    @Slot(bool)
    def setLocationConsent(self, on):
        """The answer to "use your location?" (first start, Settings, or "My location" after a no).
        No: GeoClue stops and the remembered GeoClue position is forgotten; a chosen place stays."""
        self.settings.set("location_consent", bool(on))
        self.settingsChanged.emit()
        if on:
            if self.settings.get("location_mode") == "auto":
                self.useAutoLocation()
            return
        self._stop_locator()
        self.geo_retry.stop()
        if self.locator:
            self.locator = None
        self._last_fix = None
        self.settings.set("last_location", None)
        if self.loc and self.loc.source != "place":
            self.loc, self.forecast = None, None
        if self.settings.get("location_mode") == "auto":
            self.loc_error = "off"
        self._rebuild()

    def _start_locator(self):
        if not self._geo_allowed():
            self.loc_error = self._consent_error()
            self.locating = False
            return
        from .location.geoclue import location_services_enabled
        if location_services_enabled() is False:
            self.loc_error = "disabled"
            self.locating = False
            return
        if self.locator is None:
            if self._locator_factory:
                self.locator = self._locator_factory(self._on_fix, self._on_loc_error)
            else:
                from .location.geoclue import GeoClueLocator
                self.locator = GeoClueLocator(self._on_fix, self._on_loc_error)
        self.loc_error = None
        self.locating = True
        self.locator.start()

    def _stop_locator(self):
        if self.locator:
            self.locator.stop()
        self.locating = False

    def _on_fix(self, fix):
        if self.settings.get("location_mode") != "auto" or not self._geo_allowed():
            return
        self.locating = False
        self.loc_error = None
        self._geo_failures = 0
        self.geo_retry.stop()
        self._last_fix = dict(fix)
        self.settings.set("last_location", {k: fix.get(k) for k in ("lat", "lon", "accuracy", "description", "timestamp")})
        self._apply_fix(fix, source="geoclue")

    def _saved_place_for(self, fix):
        """A rough fix (worse than 5 km) whose uncertainty circle contains a saved place → that place.
        A precise fix always wins: when you travel, GeoClue's own position is used."""
        acc = fix.get("accuracy")
        if acc is None or acc <= LOW_ACCURACY:
            return None
        best, best_d = None, None
        for i, p in enumerate(self.settings.get("places")):
            d = distance_km(p["lat"], p["lon"], fix["lat"], fix["lon"])
            if d <= acc / 1000 + 2 and (best_d is None or d < best_d):
                best, best_d = i, d
        return best

    def _apply_fix(self, fix, source):
        prev = self.loc
        idx = self._saved_place_for(fix)
        if idx is not None:
            p = self.settings.get("places")[idx]
            self.loc = Location(lat=p["lat"], lon=p["lon"], source="auto-place", name=p["name"],
                                description=fix.get("description") or "", timestamp=fix.get("timestamp"),
                                fix_accuracy=fix.get("accuracy"))
        else:
            self.loc = Location(lat=fix["lat"], lon=fix["lon"], source=source, accuracy=fix.get("accuracy"),
                                description=fix.get("description") or "", timestamp=fix.get("timestamp"),
                                name=self._reverse_name_for(fix),
                                nearby=prev.nearby if prev and prev.source in ("geoclue", "last") and
                                distance_km(prev.lat, prev.lon, fix["lat"], fix["lon"]) < 0.5 else "")
            self._lookup_nearby()
            self._maybe_reverse()
        moved = prev is None or distance_km(prev.lat, prev.lon, self.loc.lat, self.loc.lon) >= MOVE_REFETCH_KM
        if moved or prev is None:
            cached = self.cache.load(self.provider.id, self.loc.lat, self.loc.lon)
            if cached:
                self.forecast = cached
            if source != "last":
                self.refresh(True)
        self._rebuild()

    def _lookup_nearby(self):
        if not self.loc or self.loc.source not in ("geoclue", "last") or self.loc.nearby:
            return
        lat, lon = self.loc.lat, self.loc.lon
        self.pool.submit(lambda: (lat, lon, places_db.nearest(lat, lon))).add_done_callback(
            lambda f: self._nearby.emit(f.result()))

    @Slot(object)
    def _on_nearby(self, res):
        lat, lon, place = res
        if place and self.loc and self.loc.source in ("geoclue", "last") and \
                distance_km(lat, lon, self.loc.lat, self.loc.lon) < 0.5:
            self.loc.nearby = place["name"]
            self._nearby_place = place
            self._rebuild()

    @Slot()
    def confirmNearbyPlace(self):
        """"That's my place: Zakopane": save the town (its GeoNames point) and use it while the fix stays rough."""
        place = getattr(self, "_nearby_place", None)
        if not place or not self._last_fix:
            return
        self.addPlace(place["name"], place.get("country", ""), place["lat"], place["lon"])
        self._apply_fix(dict(self._last_fix), source="geoclue")

    def _on_loc_error(self, kind, detail=""):
        """GeoClue trouble. With a location already in use (last fix, saved place) this is only a
        note in the location card; the app keeps working and asks GeoClue again later."""
        log.info("location error %s: %s", kind, detail)
        self.locating = False
        self.loc_error = kind
        if kind != "denied" and self.settings.get("location_mode") == "auto":
            delay = GEO_RETRY[min(self._geo_failures, len(GEO_RETRY) - 1)]
            self._geo_failures += 1
            self.geo_retry.start(delay * 1000)
            log.info("asking GeoClue again in %ss", delay)
        self._rebuild()

    def _retry_locator(self):
        if self.settings.get("location_mode") == "auto" and self.locator:
            self.locating = True
            self.locator.refresh()
            self._rebuild()

    def _use_place(self, index, fetch=True):
        places = self.settings.get("places")
        if index is None or not 0 <= index < len(places):
            return False
        p = places[index]
        self._stop_locator()
        self.loc_error = None
        self.loc = Location(lat=p["lat"], lon=p["lon"], source="place", name=p["name"], description=p.get("detail", ""))
        self.settings.data["location_mode"] = "place"
        self.settings.set("active_place", index)
        self.forecast = self.cache.load(self.provider.id, self.loc.lat, self.loc.lon)
        if fetch:
            self.refresh(True)
        self._rebuild()
        return True

    def _reverse_name_for(self, point):
        if not self.settings.get("reverse_geocoding"):
            return ""
        rn = self.settings.get("reverse_name")
        if isinstance(rn, dict) and valid(rn.get("lat"), rn.get("lon")) and \
                distance_km(rn["lat"], rn["lon"], point["lat"], point["lon"]) < REVERSE_MOVE_KM:
            return rn.get("name") or ""
        return ""

    def _maybe_reverse(self):
        if not self.settings.get("reverse_geocoding") or not self.loc or self.loc.source == "place" or self.loc.name:
            return
        lat, lon, lang = self.loc.lat, self.loc.lon, self.settings.get("language")

        def job():
            try:
                return (lat, lon, geocoding.reverse(lat, lon, lang))
            except http.HttpError as e:
                log.info("reverse geocoding failed: %s", e)
                return (lat, lon, None)
        self.pool.submit(job).add_done_callback(lambda f: self._reversed.emit(f.result()))

    @Slot(object)
    def _on_reversed(self, res):
        lat, lon, name = res
        if not name:
            return
        self.settings.set("reverse_name", {"lat": lat, "lon": lon, "name": name})
        if self.loc and self.loc.source != "place" and distance_km(lat, lon, self.loc.lat, self.loc.lon) < REVERSE_MOVE_KM:
            self.loc.name = name
            self._rebuild()

    # ---- forecast ------------------------------------------------------------------------
    @Slot()
    def refreshNow(self):
        self.refresh(True)

    def refresh(self, force=False):
        if not self.loc:
            return
        lat, lon = self.loc.lat, self.loc.lon
        key = f"{lat:.3f},{lon:.3f}"
        last = self._last_fetch.get(key)
        if last and time.monotonic() - last < (60 if force else self.provider.min_interval):
            return                       # protect the free API from bursts (double clicks, many fixes)
        if self._busy:
            return
        self._last_fetch[key] = time.monotonic()
        self._set_busy(True)

        def job():
            try:
                fc, _raw = self.provider.fetch(lat, lon)
                return ((lat, lon), fc, None)
            except http.HttpError as e:
                return ((lat, lon), None, e)
            except Exception as e:  # noqa: BLE001 - a bug must not kill the worker silently
                log.exception("fetch failed")
                return ((lat, lon), None, http.InvalidData(str(e)))
        self.pool.submit(job).add_done_callback(lambda f: self._fetched.emit(f.result()))

    @Slot(object)
    def _on_fetched(self, res):
        (lat, lon), fc, err = res
        self._set_busy(False)
        current = self.loc and distance_km(lat, lon, self.loc.lat, self.loc.lon) < MOVE_REFETCH_KM
        if fc is not None:
            self.cache.save(fc)
            if current:
                self.forecast = fc
            self.status = None
            self._failures = 0
            self.retry_timer.stop()
            if current:
                self._check_alerts()
        else:
            self.status = (err.kind, getattr(err, "reason", "") or str(err))
            if isinstance(err, http.RateLimited):
                delay = err.retry_after
            elif isinstance(err, http.NetworkError):
                delay = BACKOFF[min(self._failures, len(BACKOFF) - 1)]
            else:
                delay = API_RETRY
            self._failures += 1
            self._retry_delay = delay
            self.retry_timer.start(delay * 1000)
            log.info("fetch failed (%s), retry in %ss", err.kind, delay)
        if not current and self.loc:
            self.refresh(True)           # the place changed while we were fetching
        self._rebuild()

    def _set_busy(self, v):
        if self._busy != v:
            self._busy = v
            self.busyChanged.emit()

    # ---- view model ----------------------------------------------------------------------
    def _status_view(self, lang):
        T = lambda k, **kw: strings.t(lang, k, **kw)  # noqa: E731
        has = self.forecast is not None
        fetched = self._view.get("meta", {}).get("fetched", "") if self._view else ""
        if self.status:
            kind, detail = self.status
            if kind == "offline":
                text = T("st.offline", time=fetched) if has else T("st.offline.nodata")
            elif kind == "rate_limited":
                text = T("st.rate_limited", min=max(1, round(getattr(self, "_retry_delay", 60) / 60)), time=fetched or "—")
            elif kind == "api":
                text = T("st.api", detail=detail or "?", time=fetched or "—")
            else:
                text = T("st.invalid", time=fetched or "—")
            return {"kind": kind, "text": text, "severity": "warning" if has else "error"}
        if has and self._view.get("meta", {}).get("stale"):
            return {"kind": "stale", "text": self._view["meta"]["staleText"], "severity": "info"}
        if not has and self.loc:
            return {"kind": "loading", "text": T("st.loading"), "severity": "info"}
        return {"kind": "", "text": "", "severity": ""}

    def _rebuild(self):
        lang = self.settings.get("language")
        units = present.Units(self.settings.get("temp_unit"), self.settings.get("wind_unit"))
        self._view = present.present_forecast(self.forecast, self.loc, lang, units=units) or {}
        if self._lightning_alert() and isinstance(self._view.get("current"), dict):
            self._view["current"]["sky"] = "storm"      # lightning seen within 30 km: the backdrop shows a storm
        if self.loc and self._lightning_raw is not None and \
                lightning.area(self.loc.lat, self.loc.lon) != self._lightning_raw.get("box") and not self._lightning_busy:
            QTimer.singleShot(0, self.refreshLightning)  # the place moved to another lightning box
        self._view["status"] = self._status_view(lang)
        self._view["hasData"] = self.forecast is not None
        self._view["alerts"] = self._alerts_view(lang)
        self._loc_view = present.present_location(self.loc, lang, self.loc_error, self.locating)
        self._loc_view["mode"] = self.settings.get("location_mode")
        if self.forecast is not None:
            self.widget.update(self._view, self._loc_view.get("name", ""), lang)
        self.changed.emit()
        self.locationChanged.emit()
        self.precipModeChanged.emit()

    # ---- rain / snow switch -----------------------------------------------------------------
    def _precip_key(self):
        """A hand-picked side holds for this place and today; a new place or a new day starts on auto."""
        if not self.loc:
            return None
        return (round(self.loc.lat, 2), round(self.loc.lon, 2), time.strftime("%Y-%m-%d", time.localtime()))

    @Property(str, notify=precipModeChanged)
    def precipMode(self):
        m = self._precip_manual
        if m and m[1] == self._precip_key():
            return m[0]
        return (self._view.get("current") or {}).get("precipAuto", "rain")

    @Slot(str)
    def setPrecipMode(self, mode):
        if mode in ("rain", "snow"):
            self._precip_manual = (mode, self._precip_key())
            self.precipModeChanged.emit()

    # ---- QML API -------------------------------------------------------------------------
    @Property("QVariantMap", notify=changed)
    def view(self):
        return self._view

    @Property("QVariantMap", notify=locationChanged)
    def location(self):
        return self._loc_view

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(str, notify=settingsChanged)
    def lang(self):
        return self.settings.get("language")

    @Property(str, notify=settingsChanged)
    def theme(self):
        return self.settings.get("theme")

    @Property(str, notify=settingsChanged)
    def tempUnit(self):
        return self.settings.get("temp_unit")

    @Property(str, notify=settingsChanged)
    def windUnit(self):
        return self.settings.get("wind_unit")

    @Property(bool, notify=settingsChanged)
    def animations(self):
        return bool(self.settings.get("animations"))

    @Slot(str)
    def setTempUnit(self, unit):
        if unit in ("c", "f"):
            self.settings.set("temp_unit", unit)
            self.settingsChanged.emit()
            self._rebuild()

    @Slot(str)
    def setWindUnit(self, unit):
        if unit in ("kmh", "ms", "mph"):
            self.settings.set("wind_unit", unit)
            self.settingsChanged.emit()
            self._rebuild()

    @Property(bool, notify=settingsChanged)
    def tray(self):
        return bool(self.settings.get("tray"))

    @Property(bool, notify=settingsChanged)
    def closeToTray(self):
        return bool(self.settings.get("close_to_tray"))

    @Slot(bool)
    def setTray(self, on):
        self.settings.set("tray", bool(on))
        if not on:
            self.settings.set("close_to_tray", False)     # no tray → closing must quit
        self.settingsChanged.emit()

    @Slot(bool)
    def setCloseToTray(self, on):
        self.settings.set("close_to_tray", bool(on))
        if on:
            self.settings.set("tray", True)
        self.settingsChanged.emit()

    @Slot(bool)
    def setAnimations(self, on):
        self.settings.set("animations", bool(on))
        self.settingsChanged.emit()

    @Property(bool, notify=settingsChanged)
    def reverseGeocoding(self):
        return bool(self.settings.get("reverse_geocoding"))

    @Property("QVariantList", notify=settingsChanged)
    def places(self):
        active = self.settings.get("active_place") if self.settings.get("location_mode") == "place" else None
        return [{"name": p["name"], "detail": p.get("detail", ""), "active": i == active,
                 "coords": present.fmt_coords(p["lat"], p["lon"], self.lang)} for i, p in enumerate(self.settings.get("places"))]

    @Property("QVariantMap", notify=searchChanged)
    def search(self):
        return self._search

    # ---- warnings --------------------------------------------------------------------------------
    def _alert_enabled(self):
        return {k: bool(self.settings.get(f"alert_{k}")) for k in alerts.KINDS}

    def _check_alerts(self, sender=None):
        """Notify about heavy rain / snowstorm / thunderstorm in the next hours, once per event."""
        if not self.forecast or not self.settings.get("alerts"):
            return []
        notified = alerts.prune(dict(self.settings.get("notified") or {}))
        events = alerts.to_notify(self.forecast, self._alert_enabled(), notified)
        place = (self._loc_view or {}).get("title") or ""
        for e in events:
            title, body = alerts.text(e, self.forecast, place, self.lang)
            (sender or notify.send)(title, body, urgent=e["kind"] == "storm")
            notified[alerts.key(e)] = int(time.time())
        self.settings.set("notified", notified)
        return events

    def _alerts_view(self, lang):
        if not self.forecast:
            return []
        place = (self._loc_view or {}).get("title") or ""
        enabled = self._alert_enabled() if self.settings.get("alerts") else {k: True for k in alerts.KINDS}
        out = []
        la = self._lightning_alert()
        if la and enabled.get("storm", True):
            title, body = self._lightning_text(la, place, lang)
            out.append({"kind": "storm", "title": title, "body": body})
        for e in alerts.find(self.forecast):
            if enabled.get(e["kind"], True):
                title, body = alerts.text(e, self.forecast, place, lang)
                out.append({"kind": e["kind"], "title": title, "body": body})
        return out

    # ---- real lightning (EUMETSAT) -------------------------------------------------------------
    def _lightning_alert(self):
        raw = self._lightning_raw
        if not raw or not self.settings.get("lightning") or not self.loc:
            return None
        if raw.get("box") != lightning.area(self.loc.lat, self.loc.lon):
            return None
        return raw.get("alert")

    def _local_hm(self, ts):
        tz = present.tzinfo_for(self.forecast) if self.forecast else None
        return present.hm(ts, tz)

    def _lightning_text(self, a, place, lang):
        T = lambda k, **kw: strings.t(lang, k, **kw)  # noqa: E731
        return (T("alert.lightning.title", place=place),
                T("alert.lightning.body", km=a["km"], dir=T("dir." + a["dir"]), time=self._local_hm(a["time"])))

    @Property("QVariantMap", notify=lightningChanged)
    def lightning(self):
        return self._lightning

    @Slot()
    def refreshLightning(self):
        if not self.settings.get("lightning"):
            if self._lightning.get("state") != "off":
                self._lightning_raw = None
                self._lightning = {"state": "off", "cells": [], "text": self.t("lightning.off")}
                self.lightningChanged.emit()
            return
        if not self.loc or self._lightning_busy:
            return
        self._lightning_busy = True
        lat, lon, mon = self.loc.lat, self.loc.lon, self.lightning_monitor

        def job():
            try:
                return (lat, lon, mon.update(lat, lon), None)
            except http.HttpError as e:
                return (lat, lon, None, e)
            except Exception as e:  # noqa: BLE001 - a bug must not kill the worker silently
                log.exception("lightning failed")
                return (lat, lon, None, http.InvalidData(str(e)))
        self.pool.submit(job).add_done_callback(lambda f: self._lightning_done.emit(f.result()))

    @Slot(object)
    def _on_lightning(self, res, sender=None):
        lat, lon, raw, err = res
        self._lightning_busy = False
        if not self.settings.get("lightning"):
            return
        had_alert = bool(self._lightning_alert())
        if raw is None:
            log.info("lightning failed: %s", err)
            self._lightning = dict(self._lightning, state="error", text=self.t("lightning.error"))
            self.lightningChanged.emit()
            return
        self._lightning_raw = raw
        self._lightning_view()
        alert = self._lightning_alert()
        if alert:
            self._notify_lightning(alert, sender)
        if bool(alert) != had_alert:
            self._rebuild()

    def _lightning_view(self):
        raw = self._lightning_raw
        if raw is None:
            return
        lang, latest = self.lang, raw["latest"]
        near = raw.get("nearest")
        if near:
            text = strings.t(lang, "lightning.near", km=near["km"], dir=strings.t(lang, "dir." + near["dir"]),
                             time=self._local_hm(near["time"]))
        else:
            text = strings.t(lang, "lightning.none", time=self._local_hm(latest))
        self._lightning = {
            "state": "ready", "text": text, "any": near is not None, "latest": self._local_hm(latest),
            "cells": [{"lat": c[0], "lon": c[1], "age": round((latest - c[2]) / 60), "level": c[3]} for c in raw["cells"]],
        }
        self.lightningChanged.emit()

    def _notify_lightning(self, alert, sender=None):
        """One notification per stormy spell: again only after an hour without strikes within 30 km."""
        if not self.settings.get("alerts") or not self.settings.get("alert_storm"):
            return False
        notified = dict(self.settings.get("notified") or {})
        last = notified.get("lightning", 0)
        now = int(time.time())
        sent = False
        if now - last > LIGHTNING_QUIET:
            place = (self._loc_view or {}).get("title") or ""
            title, body = self._lightning_text(alert, place, self.lang)
            (sender or notify.send)(title, body, urgent=True)
            sent = True
        notified["lightning"] = now          # the spell goes on while strikes keep coming
        self.settings.set("notified", notified)
        return sent

    @Property(bool, notify=settingsChanged)
    def lightningOn(self):
        return bool(self.settings.get("lightning"))

    @Slot(bool)
    def setLightning(self, on):
        self.settings.set("lightning", bool(on))
        self.settingsChanged.emit()
        if on:
            self._lightning = {"state": "loading", "cells": []}
            self.lightningChanged.emit()
        self.refreshLightning()
        self._rebuild()

    @Property(bool, notify=settingsChanged)
    def dockTemp(self):
        return bool(self.settings.get("dock_temp"))

    @Slot(bool)
    def setDockTemp(self, on):
        self.settings.set("dock_temp", bool(on))
        self.settingsChanged.emit()

    @Property(bool, notify=settingsChanged)
    def alertsOn(self):
        return bool(self.settings.get("alerts"))

    @Property("QVariantMap", notify=settingsChanged)
    def alertKinds(self):
        return self._alert_enabled()

    @Slot(bool)
    def setAlerts(self, on):
        self.settings.set("alerts", bool(on))
        self.settingsChanged.emit()

    @Slot(str, bool)
    def setAlertKind(self, kind, on):
        if kind in alerts.KINDS:
            self.settings.set(f"alert_{kind}", bool(on))
            self.settingsChanged.emit()
            self._rebuild()

    # ---- weather map ---------------------------------------------------------------------------
    @Property("QVariantMap", notify=mapChanged)
    def map(self):
        return self._map

    @Slot(int, int, float)
    def loadMap(self, w, h, span):
        """Prepare the map for a w × h view, span degrees of longitude wide, around the forecast place."""
        if not self.loc or w < 50 or h < 50:
            return
        self._map_seq += 1
        seq, lat, lon, lang = self._map_seq, self.loc.lat, self.loc.lon, self.lang
        self._map = dict(self._map, state="loading")
        self.mapChanged.emit()

        def job():
            view = maps.View(lat, lon, span, w, h)
            res = {"seq": seq, "w": w, "h": h, "span": span, "base": maps.base_map(view), "tiles": maps.radar_tiles(view),
                   "proj": {"lat0": lat, "lon0": lon, "k": view.k, "m0": view.m0}}
            try:
                g = maps.fetch_grid(view)
                s_, w_, n_, e_ = g["lats"][0], g["lons"][0], g["lats"][-1], g["lons"][-1]
                x0, y0 = view.xy(n_, w_)
                x1, y1 = view.xy(s_, e_)
                res.update(grid=g, gridRect={"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0},
                           wind=[dict(zip(("u", "v"), maps.wind_uv(g, hi))) for hi in range(len(g["times"]))])
            except http.HttpError as e:
                log.info("map forecast grid failed: %s", e)
                res["gridError"] = e.kind
            try:
                res["radar"] = maps.radar_frames()
            except http.HttpError as e:
                log.info("radar frames failed: %s", e)
                res["radarError"] = e.kind
            return res
        self.pool.submit(job).add_done_callback(lambda f: self._mapped.emit(f.result() if not f.exception() else
                                                                             {"seq": seq, "error": str(f.exception())}))

    @Slot(object)
    def _on_mapped(self, res):
        if res.get("seq") != self._map_seq:
            return                          # a newer request is under way
        if "error" in res:
            log.warning("map failed: %s", res["error"])
            self._map = {"state": "error", "error": self.t("map.error")}
            self.mapChanged.emit()
            return
        lang = self.lang
        g = res.get("grid")
        self.map_grid = g
        hours = []
        if g:
            from datetime import datetime, timedelta, timezone
            tz = timezone(timedelta(seconds=g.get("utc_offset", 0)))
            for i, ts in enumerate(g["times"]):
                d = datetime.fromtimestamp(ts, tz)
                hours.append({"time": ts, "label": d.strftime("%H:%M"),
                              "day": strings.DAYS_SHORT[lang][d.weekday()]})
        radar = res.get("radar")
        base = res["base"]
        values, storm = {}, {}
        if g:
            def series(lat, lon):
                return {k: [maps.sample(g, k, h, lat, lon) for h in range(len(g["times"]))]
                        for k in ("temp", "precip", "snow", "wind", "clouds", "storm") if k in g}
            for t in base.get("towns", []):
                t["values"] = series(t["lat"], t["lon"])
            values = series(self.loc.lat, self.loc.lon) if self.loc else {}
            near = maps.storms_near(g, self.loc.lat, self.loc.lon) if self.loc else []
            first = next((x for x in near if x), None)
            if first:
                when = hours[first["hour"]]
                storm = {"any": True, "text": strings.t(lang, "storm.near", day=when["day"], time=when["label"],
                                                         km=first["km"], dir=strings.t(lang, "dir." + first["dir"])),
                         "hours": [x["hour"] for x in near if x]}
            else:
                storm = {"any": False, "text": strings.t(lang, "storm.none"), "hours": []}
        self._map = {
            "state": "ready", "version": res["seq"], "w": res["w"], "h": res["h"], "span": res["span"],
            "base": base, "tiles": res["tiles"], "here": values, "storm": storm, "proj": res.get("proj", {}),
            # 100 km on the map (Mercator: px per degree of longitude, shrunk by cos(latitude))
            "ringPx": 100 / (111.32 * math.cos(math.radians(self.loc.lat))) * (res["w"] / res["span"]) if self.loc else 0,
            "hasGrid": g is not None, "gridRect": res.get("gridRect", {}), "hours": hours, "wind": res.get("wind", []),
            "hasRadar": radar is not None,
            "radarHost": radar["host"] if radar else "", "radarFrames": radar["frames"] if radar else [],
            "note": "" if g else self.t("map.noForecast"),
            "legends": {k: maps.legend(k) for k in maps.SCALES},
        }
        self.mapChanged.emit()

    @Property(str, constant=True)
    def version(self):
        return VERSION

    @Property(QObject, constant=True)
    def updates(self):
        """New releases on GitHub (weathernear/updates.py)."""
        return self._updates

    @Slot(str, result=str)
    def t(self, key):
        return strings.t(self.settings.get("language"), key)

    @Slot(str, str, result=str)
    def tf(self, key, value):
        """t() for texts with one {placeholder}: the value is passed to every field name used."""
        text = strings.TABLES.get(self.lang, strings.PL).get(key, key)
        import string as _s
        names = {f for _, f, _, _ in _s.Formatter().parse(text) if f}
        return text.format(**{n: value for n in names})

    @Slot(str)
    def setLanguage(self, lang):
        if lang in ("pl", "en") and lang != self.lang:
            self.settings.set("language", lang)
            self.settingsChanged.emit()
            self._lightning_view()
            self._rebuild()

    @Slot(str)
    def setTheme(self, theme):
        if theme in ("system", "light", "dark"):
            self.settings.set("theme", theme)
            self.settingsChanged.emit()

    @Slot(bool)
    def setReverseGeocoding(self, on):
        self.settings.set("reverse_geocoding", bool(on))
        if not on:
            self.settings.set("reverse_name", None)
            if self.loc and self.loc.source != "place":
                self.loc.name = ""
        self.settingsChanged.emit()
        if on:
            self._maybe_reverse()
        self._rebuild()

    @Slot()
    def useAutoLocation(self):
        self.settings.data["location_mode"] = "auto"
        self.settings.set("active_place", None)
        self.settingsChanged.emit()
        if not self._geo_allowed():
            # "My location" without a yes: no position yet, ask first
            if self.loc and self.loc.source == "place":
                self.loc, self.forecast = None, None
            self.loc_error = self._consent_error()
            self._rebuild()
            self.consentRequested.emit()
            return
        if self.loc and self.loc.source == "place":
            self.loc, self.forecast = None, None
            last = self.settings.get("last_location")
            if isinstance(last, dict) and valid(last.get("lat"), last.get("lon")):
                self._last_fix = dict(last)
                self._apply_fix(dict(last), source="last")
        if self.locator:
            self.locator.refresh()
            self.locating, self.loc_error = True, None
        else:
            self._start_locator()
        self.refresh(True)
        self._rebuild()

    @Slot(int)
    def choosePlace(self, index):
        if self._use_place(index):
            self.settingsChanged.emit()

    @Slot(str, str, float, float, result=int)
    def addPlace(self, name, detail, lat, lon):
        if not valid(lat, lon):
            return -1
        places = list(self.settings.get("places"))
        for i, p in enumerate(places):
            if distance_km(p["lat"], p["lon"], lat, lon) < 0.05:
                return i
        places.append({"name": name.strip() or present.fmt_coords(lat, lon, self.lang), "detail": detail,
                       "lat": round(lat, 5), "lon": round(lon, 5)})
        self.settings.set("places", places)
        self.settingsChanged.emit()
        return len(places) - 1

    @Slot(str, str, result=str)
    def useCoordinates(self, text, name):
        """Manual coordinates. Returns "" on success or an error text for the dialog."""
        pt = parse_coords(text)
        if not pt:
            return self.t("loc.coords.bad")
        i = self.addPlace(name, "", pt[0], pt[1])
        self.choosePlace(i)
        return ""

    @Slot(int)
    def removePlace(self, index):
        places = list(self.settings.get("places"))
        if not 0 <= index < len(places):
            return
        del places[index]
        active = self.settings.get("active_place")
        self.settings.data["places"] = places
        if active == index:
            self.settings.data["active_place"] = None
            self.settings.save()
            self.settingsChanged.emit()
            self.useAutoLocation()
            return
        if active is not None and active > index:
            self.settings.data["active_place"] = active - 1
        self.settings.save()
        self.settingsChanged.emit()
        if self.loc and self.loc.source == "auto-place" and self._last_fix:
            self._apply_fix(dict(self._last_fix), source="geoclue")      # the place it used may be gone

    @Slot(str)
    def searchPlaces(self, text):
        text = text.strip()
        self._search = {"query": text, "results": [], "error": "", "busy": len(text) >= 2}
        self.searchChanged.emit()
        if len(text) < 2:
            return
        lang = self.lang

        def job():
            try:
                return (text, geocoding.search(text, lang), "")
            except http.HttpError as e:
                key = "st.offline.nodata" if isinstance(e, http.NetworkError) else "loc.search.none"
                return (text, [], strings.t(lang, key))
        self.pool.submit(job).add_done_callback(lambda f: self._searched.emit(f.result()))

    @Slot(object)
    def _on_searched(self, res):
        text, results, error = res
        if text != self._search["query"]:
            return                       # an older search finished after a newer one started
        for r in results:
            r["coords"] = present.fmt_coords(r["lat"], r["lon"], self.lang)
        self._search = {"query": text, "results": results, "error": error, "busy": False}
        self.searchChanged.emit()

    @Slot(int)
    def chooseSearchResult(self, index):
        res = self._search.get("results") or []
        if 0 <= index < len(res):
            r = res[index]
            self.choosePlace(self.addPlace(r["name"], r["detail"], r["lat"], r["lon"]))

    @Slot()
    def relocate(self):
        self.useAutoLocation()

    @Slot(result="QVariantMap")
    def windowState(self):
        return dict(self.settings.get("window"))

    @Slot(int, int, bool)
    def saveWindowState(self, w, h, maximized):
        self.settings.set("window", {"width": max(720, w), "height": max(520, h), "maximized": bool(maximized)})
