#!/usr/bin/env python3
"""Nested test only: the tray's real Ayatana menu item "Desktop widget" switches the widget
extension of the nested GNOME Shell through its org.gnome.Shell.Extensions service.
Usage: tray_toggle.py on|off   (prints the item's state before and after)"""
import os
import sys
import time

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)
if "/run/user/" in os.environ.get("DBUS_SESSION_BUS_ADDRESS", "") and \
        os.environ["DBUS_SESSION_BUS_ADDRESS"].endswith(f"/run/user/{os.getuid()}/bus"):
    sys.exit("real session bus, refusing")
from gi.repository import GLib  # noqa: E402

from weathernear import shellext, strings, tray  # noqa: E402


class Sig:
    def emit(self):
        pass


class FakeTray:
    showWindow = quitRequested = Sig()
    backend = None

    def __init__(self):
        self.impl = None
        self.widget = shellext.WidgetSwitch(on_change=self.changed)

    def changed(self):
        if self.impl:
            self.impl.set_widget(self.widget.available, self.widget.enabled)

    def _t(self, key):
        return strings.t("pl", key)


def spin(cond, timeout=5.0):
    ctx = GLib.MainContext.default()
    end = time.time() + timeout
    while time.time() < end:
        while ctx.pending():
            ctx.iteration(False)
        if cond():
            return True
        time.sleep(0.02)
    return False


lib = tray._ayatana()
if lib is None:
    sys.exit("no AyatanaAppIndicator3/GTK 3")
t = FakeTray()
t.impl = tray._AyatanaImpl(t, lib)
spin(lambda: t.widget.available)
item = t.impl.i_widget
print("before", {"label": item.get_label(), "visible": item.get_visible(), "active": item.get_active()})
want = sys.argv[1] == "on"
item.set_active(want)                               # what a click on the check item does
ok = spin(lambda: t.widget.enabled == want)
print("after", {"ok": ok, "visible": item.get_visible(), "active": item.get_active(), "shell": t.widget.enabled})
t.impl.close()
