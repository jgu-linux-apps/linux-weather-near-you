"""The desktop widget (GNOME Shell extension weather-near-you-widget@jgu) on or off, from the tray.

GNOME Shell's own D-Bus service org.gnome.Shell.Extensions does it, the same way the Extensions
app does: EnableExtension / DisableExtension change the user's list of enabled extensions, so the
choice survives a new login. Everything is asynchronous (the app's main loop never waits on the
shell). Without GNOME Shell, or without the extension installed, `available` stays False and the
tray shows no item.
"""
import logging

log = logging.getLogger(__name__)

UUID = "weather-near-you-widget@jgu"
BUS_NAME = "org.gnome.Shell.Extensions"
PATH = "/org/gnome/Shell/Extensions"
IFACE = "org.gnome.Shell.Extensions"
STATE_ENABLED = 1           # ExtensionState.ENABLED in GNOME Shell (ENABLING = 8 counts as on too)
TIMEOUT_MS = 5000


def is_on(info):
    """True when the extension info (GetExtensionInfo / ExtensionStateChanged) says it is on."""
    if not info:
        return False
    if "enabled" in info:
        return bool(info["enabled"])
    return int(info.get("state", 0)) in (STATE_ENABLED, 8)


class WidgetSwitch:
    """Knows whether the widget is installed and on; `on_change()` runs after every change."""

    def __init__(self, on_change=None, connection=None, bus_name=BUS_NAME):
        self.on_change = on_change or (lambda: None)
        self.bus_name = bus_name
        self.available = False
        self.enabled = False
        self.conn = connection
        self._sub = 0
        try:
            from gi.repository import Gio
            if self.conn is None:
                self.conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            self._sub = self.conn.signal_subscribe(self.bus_name, IFACE, "ExtensionStateChanged", PATH, None,
                                                   Gio.DBusSignalFlags.NONE, self._on_signal)
        except Exception as e:  # noqa: BLE001 - no session bus / no GLib: no widget item
            log.info("widget switch unavailable: %s", e)
            self.conn = None
            return
        self.refresh()

    def _call(self, method, args, done):
        from gi.repository import Gio

        def finish(conn, res):
            try:
                done(conn.call_finish(res).unpack())
            except Exception as e:  # noqa: BLE001 - shell missing or refused
                log.debug("%s failed: %s", method, e)
                done(None)
        self.conn.call(self.bus_name, PATH, IFACE, method, args, None, Gio.DBusCallFlags.NONE,
                       TIMEOUT_MS, None, finish)

    def refresh(self):
        if self.conn is None:
            return
        from gi.repository import GLib
        self._call("GetExtensionInfo", GLib.Variant("(s)", (UUID,)), self._on_info)

    def _on_info(self, result):
        info = result[0] if result else {}
        self._apply(bool(info), is_on(info))

    def _on_signal(self, conn, sender, path, iface, signal, params):
        uuid, info = params.unpack()
        if uuid == UUID:
            self._apply(bool(info) and int(info.get("state", 0)) != 99, is_on(info))   # 99 = uninstalled

    def _apply(self, available, enabled):
        if (available, enabled) != (self.available, self.enabled):
            self.available, self.enabled = available, enabled
            self.on_change()

    def set_enabled(self, on):
        """Switch the widget on or off; the shell's answer (a state signal) updates `enabled`."""
        if self.conn is None or not self.available:
            return
        from gi.repository import GLib
        self._call("EnableExtension" if on else "DisableExtension", GLib.Variant("(s)", (UUID,)),
                   lambda _r: self.refresh())

    def close(self):
        if self.conn is not None and self._sub:
            self.conn.signal_unsubscribe(self._sub)
        self._sub = 0
