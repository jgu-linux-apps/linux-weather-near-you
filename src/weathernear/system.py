"""`System` for QML: the desktop's light/dark and animation settings (GNOME GSettings, live),
whether our window can be seen, whether a tray host exists, fonts and the data folder URL."""
from PySide6.QtCore import QEvent, QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QFontDatabase


def _system_dark_watcher(on_change):
    """GNOME's color-scheme ('prefer-dark'); Qt's own detection depends on the platform theme plugin,
    GSettings is what GNOME Settings actually changes. Returns (current, keepalive object)."""
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio
        src = Gio.SettingsSchemaSource.get_default()
        schema = src.lookup("org.gnome.desktop.interface", True) if src else None
        if schema is None or not schema.has_key("color-scheme"):
            return False, None
        s = Gio.Settings.new("org.gnome.desktop.interface")
        s.connect("changed::color-scheme", lambda st, _k: on_change(st.get_string("color-scheme") == "prefer-dark"))
        return s.get_string("color-scheme") == "prefer-dark", s
    except Exception:  # noqa: BLE001
        return False, None


def _system_animations_watcher(on_change):
    """GNOME 'enable-animations' (Settings → Accessibility → Reduce animation). Returns (current, keepalive)."""
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio
        src = Gio.SettingsSchemaSource.get_default()
        schema = src.lookup("org.gnome.desktop.interface", True) if src else None
        if schema is None or not schema.has_key("enable-animations"):
            return True, None
        s = Gio.Settings.new("org.gnome.desktop.interface")
        s.connect("changed::enable-animations", lambda st, _k: on_change(st.get_boolean("enable-animations")))
        return s.get_boolean("enable-animations"), s
    except Exception:  # noqa: BLE001
        return True, None


class System(QObject):
    darkChanged = Signal()
    animationsChanged = Signal()
    exposedChanged = Signal()

    def __init__(self, root):
        super().__init__()
        self._root = root
        self._dark, self._keep = _system_dark_watcher(self._set)
        self._anim, self._keep_anim = _system_animations_watcher(self._set_anim)
        self._exposed = True
        self._win = None

    def watch(self, win):
        """Track whether the window can be seen (Expose events; on Wayland a minimized or
        hidden window stops being exposed, there is no 'minimized' state to read)."""
        self._win = win
        win.destroyed.connect(self._forget)
        win.installEventFilter(self)
        win.visibilityChanged.connect(lambda *_: self._update_exposed())

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Type.Expose, QEvent.Type.Hide, QEvent.Type.Show):
            QTimer.singleShot(0, self._update_exposed)
        return False

    def _forget(self, *_):
        self._win = None

    def _update_exposed(self):
        try:
            v = bool(self._win and self._win.isVisible() and self._win.isExposed())
        except RuntimeError:          # the window is already gone (shutdown)
            self._win = None
            return
        if v != self._exposed:
            self._exposed = v
            self.exposedChanged.emit()

    @Property(bool, notify=exposedChanged)
    def exposed(self):
        return self._exposed

    def _set_anim(self, v):
        if v != self._anim:
            self._anim = v
            self.animationsChanged.emit()

    @Property(bool, notify=animationsChanged)
    def animations(self):
        return self._anim

    @Slot(result=bool)
    def trayAvailable(self):
        from .tray import Tray
        return Tray.available()

    def _set(self, v):
        if v != self._dark:
            self._dark = v
            self.darkChanged.emit()

    @Property(bool, notify=darkChanged)
    def dark(self):
        return self._dark

    @Property("QStringList", constant=True)
    def fonts(self):
        return QFontDatabase.families()

    @Property(str, constant=True)
    def root(self):
        return QUrl.fromLocalFile(self._root + "/").toString()

