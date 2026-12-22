"""Top bar icon.

Preferred: Ayatana AppIndicator 3 (gir1.2-ayatanaappindicator3-0.1). The temperature is a *label*
next to the icon, so GNOME Shell draws it in the panel's own font and colour, exactly as readable as
the clock. The icon is the full-colour weather glyph. The menu is a GTK menu exported over
com.canonical.dbusmenu (the only menu format the Ubuntu AppIndicator extension understands; the
GLib-only Ayatana library exports org.gtk.Menus, which GNOME shows as an icon without a menu).
It is created once and its labels are updated in place.

Fallback (library missing): QSystemTrayIcon with the temperature painted into the icon.

Missing data shows no number: the app icon and "no data" instead.
"""
import logging
import os
import shutil

from PySide6.QtCore import QObject, QPointF, Qt, Signal, Slot
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from . import shellext, strings
from .paths import cache_dir, data_root
from .version import PKG

log = logging.getLogger(__name__)
SIZES = (16, 22, 24, 32, 48, 64)
ICON_REV = 2          # bump when the tray artwork changes: the AppIndicator extension caches icons by name


# ---- Qt fallback artwork --------------------------------------------------------------------
def render_icon(temp_text, glyph, size=64, font_family="Outfit"):
    """QPixmap: temperature digits (white, dark outline) + weather glyph top-right (fallback tray)."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    if glyph:
        gs = int(size * 0.52)
        g = QIcon(os.path.join(data_root(), "icons", "weather", f"{glyph}.svg")).pixmap(gs, gs)
        p.drawPixmap(size - gs + int(size * 0.04), -int(size * 0.06), g)
    if temp_text:
        text = temp_text + "°"
        font = QFont(font_family)
        font.setWeight(QFont.Weight.Bold)
        try:
            font.setVariableAxis(QFont.Tag("wght"), 700)
        except (AttributeError, TypeError):
            pass
        px = size * 0.80
        while True:
            font.setPixelSize(max(1, int(px)))
            path = QPainterPath()
            path.addText(QPointF(0, 0), font, text)
            r = path.boundingRect()
            if (r.width() <= size * 0.96 and r.height() <= size * 0.72) or px <= size * 0.3:
                break
            px -= 0.5
        path.translate(-r.left() + (size - r.width()) / 2, size - r.bottom() - size * 0.02)
        p.setPen(QPen(QColor(10, 12, 24, 220), max(1.0, size / 18), Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawPath(path)
    p.end()
    return pm


def app_icon():
    icon = QIcon.fromTheme("linux-weather-near-you")
    if icon.isNull():
        icon = QIcon(os.path.join(data_root(), "icons", "hicolor", "scalable", "apps", "linux-weather-near-you-dark.svg"))
    return icon


def make_icon(temp_text, glyph, font_family="Outfit"):
    icon = QIcon()
    for s in SIZES:
        icon.addPixmap(render_icon(temp_text, glyph, s, font_family))
    return icon


def _ayatana():
    """(AyatanaAppIndicator3, Gtk) or None. GTK 3 lives next to Qt on the same GLib main loop;
    it only builds the exported menu, it shows no windows."""
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("AyatanaAppIndicator3", "0.1")
        from gi.repository import AyatanaAppIndicator3, Gtk
        ok = Gtk.init_check()
        if isinstance(ok, tuple):
            ok = ok[0]
        return (AyatanaAppIndicator3, Gtk) if ok else None
    except (ImportError, ValueError):
        return None


class Tray(QObject):
    """Emits showWindow / toggleWindow / quitRequested; reads its data from the Backend."""
    toggleWindow = Signal()
    showWindow = Signal()
    quitRequested = Signal()

    def __init__(self, backend, parent=None, prefer_ayatana=True):
        super().__init__(parent)
        self.backend = backend
        self.impl = None
        self._prefer_ayatana = prefer_ayatana
        backend.changed.connect(self.update)
        backend.locationChanged.connect(self.update)
        backend.settingsChanged.connect(self._apply_settings)
        # "Desktop widget" on/off (the GNOME Shell extension); the item shows only when it is installed
        self.widget = shellext.WidgetSwitch(on_change=self._widget_changed)
        self._apply_settings()

    @staticmethod
    def available():
        return _ayatana() is not None or QSystemTrayIcon.isSystemTrayAvailable()

    @property
    def kind(self):
        return self.impl.kind if self.impl else ""

    def _t(self, key):
        return strings.t(self.backend.lang, key)

    @Slot()
    def _apply_settings(self):
        want = bool(self.backend.settings.get("tray"))
        if want and self.impl is None:
            lib = _ayatana() if self._prefer_ayatana else None
            self.impl = _AyatanaImpl(self, lib) if lib else _QtImpl(self)
            log.info("tray: %s", self.impl.kind)
        elif not want and self.impl is not None:
            self.impl.close()
            self.impl = None
            return
        if self.impl is not None:
            self.impl.retranslate()
            self.impl.set_widget(self.widget.available, self.widget.enabled)
            self.update()

    def _widget_changed(self):
        if self.impl is not None:
            self.impl.set_widget(self.widget.available, self.widget.enabled)

    def summary(self):
        v = self.backend.view or {}
        cur = v.get("current") or {}
        loc = self.backend.location or {}
        temp = cur.get("temp") if cur.get("tempRaw") is not None else None
        unit = (v.get("units") or {}).get("temp", "°C")
        line = f"{loc.get('title', '')}: {temp}{unit}, {cur.get('condition', '')}" if temp else self._t("st.nodata")
        days = []
        for d in (v.get("days") or [])[:7]:
            chance = f" · {d['chance']}%" if (d.get("chanceRaw") or 0) >= 20 else ""
            days.append(f"{d['label']} {d['date']} · {d['condition']} · {d['hi']}° / {d['lo']}°{chance}")
        return temp, (cur.get("icon") if temp else None), line, days

    @Slot()
    def update(self):
        if self.impl is not None:
            self.impl.update(*self.summary())

    def hide(self):
        if self.impl is not None:
            self.impl.close()
            self.impl = None
        self.widget.close()

    def take_activation_token(self):
        """The XDG activation token of the last click in the panel (Wayland), or None."""
        return self.impl.take_token() if self.impl is not None and hasattr(self.impl, "take_token") else None


class _AyatanaImpl:
    kind = "ayatana"

    def __init__(self, tray, lib):
        A, Gtk = lib
        self.tray, self.A = tray, A
        self.icon_dir = os.path.join(cache_dir(), "tray-icons")
        os.makedirs(self.icon_dir, exist_ok=True)
        self.ind = A.Indicator.new(PKG, "linux-weather-near-you", A.IndicatorCategory.APPLICATION_STATUS)
        self.ind.set_icon_theme_path(self.icon_dir)
        menu = Gtk.Menu()
        self.summary = Gtk.MenuItem.new_with_label("")
        self.summary.set_sensitive(False)
        menu.append(self.summary)
        # forecast: two fold-out submenus with fixed rows, only their labels change
        self.day_rows = {}
        self.i_days = {}
        for n in (3, 7):
            item = Gtk.MenuItem.new_with_label("")
            sub = Gtk.Menu()
            rows = []
            for _ in range(n):
                r = Gtk.MenuItem.new_with_label("")
                r.connect("activate", lambda *_: tray.showWindow.emit())
                sub.append(r)
                rows.append(r)
            item.set_submenu(sub)
            menu.append(item)
            self.day_rows[n], self.i_days[n] = rows, item
        menu.append(Gtk.SeparatorMenuItem())
        self.i_show = Gtk.MenuItem.new_with_label("")
        self.i_show.connect("activate", lambda *_: tray.showWindow.emit())
        self.i_refresh = Gtk.MenuItem.new_with_label("")
        self.i_refresh.connect("activate", lambda *_: tray.backend.refreshNow())
        self.i_quit = Gtk.MenuItem.new_with_label("")
        self.i_quit.connect("activate", lambda *_: tray.quitRequested.emit())
        self.i_widget = Gtk.CheckMenuItem.new_with_label("")
        self._widget_sync = False
        self.i_widget.connect("toggled", self._on_widget_toggled)
        menu.append(self.i_show)
        menu.append(self.i_refresh)
        menu.append(self.i_widget)
        menu.append(Gtk.SeparatorMenuItem())
        menu.append(self.i_quit)
        menu.show_all()
        self.i_widget.set_visible(False)
        self.menu = menu                             # keep a reference for the whole run
        self.ind.set_menu(menu)
        # middle click (and left click where the host supports it) shows the window
        self.ind.set_secondary_activate_target(self.i_show)
        self._last = None
        self.retranslate()
        self.ind.set_status(A.IndicatorStatus.ACTIVE)
        self._watch_activation_tokens()

    # GNOME's AppIndicator extension hands every click an XDG activation token through
    # org.kde.StatusNotifierItem.ProvideXdgActivationToken. libayatana-appindicator3 does not
    # implement that method, so without this the window can't be raised over other windows on
    # Wayland (focus-stealing prevention). A message filter on the same connection takes the
    # token and answers the call.
    def _watch_activation_tokens(self):
        from gi.repository import Gio
        self.token = None
        try:
            self.conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            self._filter_id = self.conn.add_filter(self._dbus_filter)
        except Exception as e:  # noqa: BLE001
            log.info("no activation-token filter: %s", e)
            self.conn = None

    def _dbus_filter(self, conn, msg, incoming):
        from gi.repository import Gio
        try:
            if (incoming and msg.get_message_type() == Gio.DBusMessageType.METHOD_CALL
                    and msg.get_member() == "ProvideXdgActivationToken"
                    and msg.get_interface() == "org.kde.StatusNotifierItem"):
                body = msg.get_body()
                self.token = body.unpack()[0] if body is not None else None
                conn.send_message(Gio.DBusMessage.new_method_reply(msg), Gio.DBusSendMessageFlags.NONE)
                return None                      # handled here (runs on GDBus' worker thread)
        except Exception as e:  # noqa: BLE001 - a filter must never break the connection
            log.debug("activation filter: %s", e)
        return msg

    def take_token(self):
        t, self.token = self.token, None
        return t

    def _on_widget_toggled(self, item):
        if not self._widget_sync:
            self.tray.widget.set_enabled(item.get_active())

    def set_widget(self, available, enabled):
        self._widget_sync = True                 # a change from the shell, not a click
        try:
            self.i_widget.set_active(enabled)
        finally:
            self._widget_sync = False
        self.i_widget.set_visible(available)

    def _icon_name(self, glyph):
        name = f"wny-tray-{glyph}-{ICON_REV}"
        dst = os.path.join(self.icon_dir, name + ".svg")
        if not os.path.exists(dst):
            try:
                # tray variant: outlined so it reads on a light and a dark top bar (tools/make_tray_icons.py)
                shutil.copyfile(os.path.join(data_root(), "icons", "weather-tray", f"{glyph}.svg"), dst)
            except OSError as e:
                log.warning("tray icon copy failed: %s", e)
        return name

    def retranslate(self):
        t = self.tray._t
        self.i_show.set_label(t("tray.show"))
        self.i_refresh.set_label(t("action.refresh"))
        self.i_widget.set_label(t("tray.widget"))
        self.i_quit.set_label(t("action.quit"))
        for n, item in self.i_days.items():
            item.set_label(t(f"tray.days{n}"))
        self.ind.set_title(t("app.title"))
        self._last = None

    def update(self, temp, glyph, line, days=()):
        key = (temp, glyph, line, tuple(days))
        if key == self._last:
            return
        self._last = key
        for n, rows in self.day_rows.items():
            for i, r in enumerate(rows):
                r.set_label(days[i] if i < len(days) else "—")
            self.i_days[n].set_sensitive(len(days) > 0)
        if temp:
            self.ind.set_icon_full(self._icon_name(glyph), line)
            self.ind.set_label(f"{temp}°", "−00°")
        else:
            self.ind.set_icon_full("linux-weather-near-you", line)
            self.ind.set_label("", "")
        self.summary.set_label(line)

    def close(self):
        self.ind.set_status(self.A.IndicatorStatus.PASSIVE)
        if getattr(self, "conn", None) is not None:
            self.conn.remove_filter(self._filter_id)
            self.conn = None


class _QtImpl:
    kind = "qt"

    def __init__(self, tray):
        self.tray = tray
        self.icon = QSystemTrayIcon(app_icon())
        self.icon.activated.connect(self._on_activated)
        # one menu for the whole run: re-creating it left the panel with a stale copy whose
        # actions were already deleted (Quit did nothing)
        self.menu = QMenu()
        self.summary = self.menu.addAction("")
        self.summary.setEnabled(False)
        self.day_rows, self.sub_days = {}, {}
        for n in (3, 7):
            sub = self.menu.addMenu("")
            self.sub_days[n] = sub
            self.day_rows[n] = []
            for _ in range(n):
                a = sub.addAction("")
                a.triggered.connect(lambda: tray.showWindow.emit())
                self.day_rows[n].append(a)
        self.menu.addSeparator()
        self.a_show = self.menu.addAction("")
        self.a_show.triggered.connect(lambda: tray.showWindow.emit())
        self.a_refresh = self.menu.addAction("")
        self.a_refresh.triggered.connect(lambda: tray.backend.refreshNow())
        self.a_widget = self.menu.addAction("")
        self.a_widget.setCheckable(True)
        self.a_widget.setVisible(False)
        self.a_widget.triggered.connect(lambda on: tray.widget.set_enabled(on))   # clicks only, not setChecked
        self.menu.addSeparator()
        self.a_quit = self.menu.addAction("")
        self.a_quit.triggered.connect(lambda: tray.quitRequested.emit())
        self.icon.setContextMenu(self.menu)
        self._last = None
        self.retranslate()
        self.icon.show()

    def retranslate(self):
        t = self.tray._t
        self.a_show.setText(t("tray.show"))
        self.a_refresh.setText(t("action.refresh"))
        self.a_widget.setText(t("tray.widget"))
        self.a_quit.setText(t("action.quit"))
        for n, sub in self.sub_days.items():
            sub.setTitle(t(f"tray.days{n}"))

    def set_widget(self, available, enabled):
        self.a_widget.setChecked(enabled)
        self.a_widget.setVisible(available)

    def _on_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.tray.toggleWindow.emit()

    def update(self, temp, glyph, line, days=()):
        for n, rows in self.day_rows.items():
            for i, a in enumerate(rows):
                a.setText(days[i] if i < len(days) else "—")
        if (temp, glyph) != self._last:
            self._last = (temp, glyph)
            self.icon.setIcon(make_icon(temp, glyph) if temp else app_icon())
        self.icon.setToolTip(line)
        self.summary.setText(line)

    def close(self):
        self.icon.hide()
        self.icon.deleteLater()
