"""Desktop widget on/off from the tray (weathernear/shellext.py) against a fake GNOME Shell
Extensions service. The fake owns its own bus name, so even on a real session bus it never talks
to the real GNOME Shell; the test suite runs under dbus-run-session anyway."""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

try:
    from gi.repository import Gio, GLib
except ImportError:  # pragma: no cover
    Gio = None

from weathernear import shellext  # noqa: E402

FAKE_NAME = "org.jgu.WnyTest.FakeShellExtensions"
XML = """<node><interface name="org.gnome.Shell.Extensions">
  <method name="GetExtensionInfo"><arg type="s" direction="in"/><arg type="a{sv}" direction="out"/></method>
  <method name="EnableExtension"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
  <method name="DisableExtension"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
  <signal name="ExtensionStateChanged"><arg type="s"/><arg type="a{sv}"/></signal>
</interface></node>"""


class FakeShell:
    def __init__(self, conn, installed=True, state=1):
        self.conn, self.installed, self.state, self.calls = conn, installed, state, []
        node = Gio.DBusNodeInfo.new_for_xml(XML)
        self.reg = conn.register_object(shellext.PATH, node.interfaces[0], self._method, None, None)

    def info(self):
        if not self.installed:
            return {}
        return {"uuid": GLib.Variant("s", shellext.UUID), "state": GLib.Variant("d", float(self.state)),
                "enabled": GLib.Variant("b", self.state == 1)}

    def _method(self, conn, sender, path, iface, method, params, invocation):
        self.calls.append(method)
        if method == "GetExtensionInfo":
            invocation.return_value(GLib.Variant("(a{sv})", (self.info(),)))
            return
        self.state = 1 if method == "EnableExtension" else 2
        invocation.return_value(GLib.Variant("(b)", (True,)))
        conn.emit_signal(None, shellext.PATH, shellext.IFACE, "ExtensionStateChanged",
                         GLib.Variant("(sa{sv})", (shellext.UUID, self.info())))

    def close(self):
        self.conn.unregister_object(self.reg)


def spin(cond, timeout=3.0):
    ctx = GLib.MainContext.default()
    end = time.time() + timeout
    while time.time() < end:
        while ctx.pending():
            ctx.iteration(False)
        if cond():
            return True
        time.sleep(0.01)
    return False


class Pure(unittest.TestCase):
    def test_is_on(self):
        self.assertFalse(shellext.is_on({}))
        self.assertTrue(shellext.is_on({"enabled": True, "state": 2}))      # the shell's own flag wins
        self.assertTrue(shellext.is_on({"state": 1.0}))
        self.assertTrue(shellext.is_on({"state": 8}))                        # enabling
        self.assertFalse(shellext.is_on({"state": 2}))


@unittest.skipIf(Gio is None, "PyGObject not installed")
class Switch(unittest.TestCase):
    def setUp(self):
        self.conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.owner = Gio.bus_own_name_on_connection(self.conn, FAKE_NAME, Gio.BusNameOwnerFlags.NONE, None, None)
        self.changes = []

    def tearDown(self):
        Gio.bus_unown_name(self.owner)

    def switch(self):
        return shellext.WidgetSwitch(on_change=lambda: self.changes.append(1), connection=self.conn,
                                     bus_name=FAKE_NAME)

    def test_installed_and_on(self):
        fake = FakeShell(self.conn, state=1)
        try:
            sw = self.switch()
            self.assertTrue(spin(lambda: sw.available))
            self.assertTrue(sw.enabled)
            sw.set_enabled(False)
            self.assertTrue(spin(lambda: not sw.enabled))
            self.assertEqual(fake.state, 2)
            sw.set_enabled(True)
            self.assertTrue(spin(lambda: sw.enabled))
            self.assertIn("EnableExtension", fake.calls)
            sw.close()
        finally:
            fake.close()

    def test_not_installed_shows_nothing(self):
        fake = FakeShell(self.conn, installed=False)
        try:
            sw = self.switch()
            self.assertTrue(spin(lambda: "GetExtensionInfo" in fake.calls))
            spin(lambda: False, 0.2)
            self.assertFalse(sw.available)
            sw.set_enabled(True)                     # nothing to switch: no call to the shell
            spin(lambda: False, 0.2)
            self.assertNotIn("EnableExtension", fake.calls)
            sw.close()
        finally:
            fake.close()

    def test_no_shell_on_the_bus(self):
        sw = shellext.WidgetSwitch(connection=self.conn, bus_name="org.jgu.WnyTest.Nobody")
        spin(lambda: False, 0.3)
        self.assertFalse(sw.available)
        sw.close()

    def test_change_from_the_extensions_app(self):
        """Switched off elsewhere (Extensions app): the tray item follows the shell's signal."""
        fake = FakeShell(self.conn, state=1)
        try:
            sw = self.switch()
            self.assertTrue(spin(lambda: sw.enabled))
            fake.state = 2
            self.conn.emit_signal(None, shellext.PATH, shellext.IFACE, "ExtensionStateChanged",
                                  GLib.Variant("(sa{sv})", (shellext.UUID, fake.info())))
            self.assertTrue(spin(lambda: not sw.enabled))
            sw.close()
        finally:
            fake.close()


if __name__ == "__main__":
    unittest.main()
