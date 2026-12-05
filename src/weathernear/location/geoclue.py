"""GeoClue2 over D-Bus (Gio), asynchronous, on the GLib main context.

Qt on Linux runs on the GLib event dispatcher, so these callbacks arrive on the UI thread.
GeoClue asks the desktop's agent (GNOME Shell) whether this app may see the location; the answer
can be "no", the service can be missing, or Wi-Fi positioning can fail. Each case is reported with
its own error kind so the UI can explain it and offer picking the place by hand.
"""
import logging
import time

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from ..version import APP_ID  # noqa: E402

log = logging.getLogger(__name__)

BUS = "org.freedesktop.GeoClue2"
MANAGER_PATH = "/org/freedesktop/GeoClue2/Manager"
ACCURACY_EXACT = 8
FIX_TIMEOUT = 45          # seconds without a fix → "timeout" (the last fix, if any, stays in use)


class GeoClueLocator:
    """start() → on_fix(dict lat, lon, accuracy, altitude, description, timestamp) for every new fix,
    on_error(kind, detail) with kind in: unavailable, denied, disabled, timeout, failed."""

    def __init__(self, on_fix, on_error):
        self.on_fix = on_fix
        self.on_error = on_error
        self.bus = None
        self.client_path = None
        self._sub = None
        self._timeout = None
        self._got_fix = False
        self.running = False

    # ---- lifecycle -------------------------------------------------------------------------
    def start(self):
        if self.running:
            return
        self.running = True
        self._got_fix = False
        Gio.bus_get(Gio.BusType.SYSTEM, None, self._on_bus)

    def stop(self):
        self.running = False
        self._clear_timeout()
        if self.bus and self._sub:
            self.bus.signal_unsubscribe(self._sub)
            self._sub = None
        if self.bus and self.client_path:
            self.bus.call(BUS, self.client_path, f"{BUS}.Client", "Stop", None, None,
                          Gio.DBusCallFlags.NONE, 5000, None, None)
        self.client_path = None

    def refresh(self):
        """Ask for a fresh fix (restart the client)."""
        self.stop()
        self.start()

    # ---- helpers ---------------------------------------------------------------------------
    def _fail(self, kind, detail=""):
        log.info("GeoClue: %s %s", kind, detail)
        self._clear_timeout()
        if self.running:
            self.running = False
            self.on_error(kind, detail)

    def _clear_timeout(self):
        if self._timeout:
            GLib.source_remove(self._timeout)
            self._timeout = None

    @staticmethod
    def _error_kind(err):
        name = Gio.DBusError.get_remote_error(err) or ""
        msg = err.message or ""
        if "ServiceUnknown" in name or "NameHasNoOwner" in name or "Spawn" in name:
            return "unavailable"
        if "AccessDenied" in name:
            return "denied"
        # the system service did not answer in time (seen on this machine: geoclue.service
        # "start operation timed out"); it usually works again a minute later
        if "NoReply" in name or "TimedOut" in name or "Timeout" in name or err.matches(Gio.io_error_quark(), Gio.IOErrorEnum.TIMED_OUT) \
                or "timed out" in msg.lower() or "Timeout was reached" in msg:
            return "timeout"
        return "failed"

    def _call(self, path, iface, method, params, reply_type, done):
        def finish(bus, res):
            try:
                done(bus.call_finish(res))
            except GLib.Error as e:
                self._fail(self._error_kind(e), e.message)
        self.bus.call(BUS, path, iface, method, params, reply_type, Gio.DBusCallFlags.NONE, 10000, None, finish)

    def _set(self, prop, variant, done):
        self._call(self.client_path, "org.freedesktop.DBus.Properties", "Set",
                   GLib.Variant("(ssv)", (f"{BUS}.Client", prop, variant)), None, lambda _r: done())

    # ---- steps -----------------------------------------------------------------------------
    def _on_bus(self, _src, res):
        try:
            self.bus = Gio.bus_get_finish(res)
        except GLib.Error as e:
            self._fail("unavailable", e.message)
            return
        self._call(MANAGER_PATH, f"{BUS}.Manager", "GetClient", None, GLib.VariantType("(o)"), self._on_client)

    def _on_client(self, reply):
        self.client_path = reply.unpack()[0]
        self._sub = self.bus.signal_subscribe(BUS, f"{BUS}.Client", "LocationUpdated", self.client_path, None,
                                              Gio.DBusSignalFlags.NONE, self._on_updated)
        # DesktopId must match the installed .desktop file, the agent shows it in the permission prompt
        self._set("DesktopId", GLib.Variant("s", APP_ID),
                  lambda: self._set("RequestedAccuracyLevel", GLib.Variant("u", ACCURACY_EXACT),
                                    lambda: self._set("DistanceThreshold", GLib.Variant("u", 100), self._start)))

    def _start(self):
        self._call(self.client_path, f"{BUS}.Client", "Start", None, None, lambda _r: self._arm_timeout())

    def _arm_timeout(self):
        self._clear_timeout()

        def expired():
            self._timeout = None
            if not self._got_fix:
                self.on_error("timeout", "")
            return GLib.SOURCE_REMOVE
        self._timeout = GLib.timeout_add_seconds(FIX_TIMEOUT, expired)

    def _on_updated(self, _bus, _sender, _path, _iface, _signal, params):
        new_path = params.unpack()[1]
        self._call(new_path, "org.freedesktop.DBus.Properties", "GetAll",
                   GLib.Variant("(s)", (f"{BUS}.Location",)), GLib.VariantType("(a{sv})"), self._on_props)

    def _on_props(self, reply):
        p = reply.unpack()[0]
        try:
            lat, lon = float(p["Latitude"]), float(p["Longitude"])
        except (KeyError, TypeError, ValueError):
            self._fail("failed", "location without coordinates")
            return
        ts = p.get("Timestamp")
        alt = p.get("Altitude")
        self._got_fix = True
        self._clear_timeout()
        self.on_fix({
            "lat": lat, "lon": lon,
            "accuracy": float(p.get("Accuracy")) if p.get("Accuracy") is not None else None,
            # -1.7976931348623157e+308 = unknown altitude in GeoClue
            "altitude": float(alt) if alt is not None and alt > -1e300 else None,
            "description": str(p.get("Description") or ""),
            "timestamp": int(ts[0]) if isinstance(ts, tuple) and ts else int(time.time()),
        })


def location_services_enabled():
    """GNOME's 'Location Services' switch. None when the schema is not installed."""
    try:
        src = Gio.SettingsSchemaSource.get_default()
        if src is None or src.lookup("org.gnome.system.location", True) is None:
            return None
        return Gio.Settings.new("org.gnome.system.location").get_boolean("enabled")
    except Exception:  # noqa: BLE001 - any GSettings trouble means "unknown"
        return None
