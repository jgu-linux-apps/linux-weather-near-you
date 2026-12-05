"""Desktop notifications through org.freedesktop.Notifications (GNOME Shell shows them)."""
import logging

log = logging.getLogger(__name__)


def send(title, body, icon="linux-weather-near-you", app_name="Pogoda Blisko Ciebie", urgent=False):
    """Fire-and-forget; returns False when there is no notification service."""
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        hints = {"desktop-entry": GLib.Variant("s", "com.jgu.LinuxWeatherNearYou"),
                 "urgency": GLib.Variant("y", 2 if urgent else 1)}
        bus.call("org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications",
                 "Notify", GLib.Variant("(susssasa{sv}i)", (app_name, 0, icon, title, body, [], hints, -1)),
                 None, Gio.DBusCallFlags.NONE, 5000, None, None)
        return True
    except Exception as e:  # noqa: BLE001 - no bus / no service: the in-app banner still shows it
        log.info("notification not sent: %s", e)
        return False
