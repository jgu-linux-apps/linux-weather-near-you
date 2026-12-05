"""Dock icon with the current temperature.

GNOME's dock shows the icon named in the .desktop file (linux-weather-near-you), looked up in the
icon theme. A copy in ~/.local/share/icons/hicolor/scalable/apps wins over /usr/share, and touching
the theme folders makes the shell read it again; the light/dark helper (icon-watch.sh) works the
same way. While the app runs it writes there the app tile with a temperature badge:

* light system theme: Aurora gradient badge with white digits;
* dark system theme: pale badge with navy digits and a gradient rim, on the navy tile.

The digits are vector outlines made from the bundled Outfit font, so the icon looks the same
whatever fonts the shell has. Both variants also go to ~/.local/share/linux-weather-near-you/ so
the helper picks the right one when the system theme changes; it ignores them once they are older
than 90 minutes (the app rewrites them every 30), so a crashed app never leaves an old temperature.
When the app quits (or the option is off) the plain icon comes back.
"""
import logging
import os
import time

from PySide6.QtCore import QObject, Slot

from .paths import data_root

log = logging.getLogger(__name__)

ICON_NAME = "linux-weather-near-you"
REWRITE_AFTER = 30 * 60          # s: keep the files fresh for the helper's 90-minute check


def data_home():
    override = os.environ.get("WNY_HOME")
    if override:
        return os.path.join(override, "xdg_data_home")
    return os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")


def icon_dir():
    return os.path.join(data_home(), "icons", "hicolor", "scalable", "apps")


def state_dir():
    return os.path.join(data_home(), ICON_NAME)


def text_path(text, family="Outfit", weight=700):
    """SVG path data of `text` (outline, font units ~ px at 100 px) and its bounding box."""
    from PySide6.QtGui import QFont, QPainterPath
    font = QFont(family)
    font.setPixelSize(100)
    font.setWeight(QFont.Weight(weight))
    try:
        font.setVariableAxis(QFont.Tag("wght"), float(weight))   # Outfit is a variable font (default: Thin)
    except (AttributeError, TypeError):
        pass
    p = QPainterPath()
    p.addText(0, 0, font, text)
    parts, i, n = [], 0, p.elementCount()
    while i < n:
        e = p.elementAt(i)
        if e.type == QPainterPath.ElementType.MoveToElement:
            parts.append(f"M{e.x:.2f} {e.y:.2f}")
        elif e.type == QPainterPath.ElementType.LineToElement:
            parts.append(f"L{e.x:.2f} {e.y:.2f}")
        elif e.type == QPainterPath.ElementType.CurveToElement and i + 2 < n:
            c2, end = p.elementAt(i + 1), p.elementAt(i + 2)
            parts.append(f"C{e.x:.2f} {e.y:.2f} {c2.x:.2f} {c2.y:.2f} {end.x:.2f} {end.y:.2f}")
            i += 2
        i += 1
    r = p.boundingRect()
    return " ".join(parts), (r.x(), r.y(), r.width(), r.height())


# badge geometry in the 512 × 512 icon
BADGE = (28, 288, 456, 196)          # x, y, w, h
TEXT_H, TEXT_W = 132, 388            # the digits fit inside this box


def build_svg(temp_text, dark, family="Outfit"):
    """The app tile (glyph moved up) with a temperature badge at the bottom."""
    d, (bx, by, bw, bh) = text_path(temp_text, family)
    scale = min(TEXT_H / bh, TEXT_W / bw) if bw > 0 and bh > 0 else 1
    x0, y0, w, h = BADGE
    tx = x0 + w / 2 - (bx + bw / 2) * scale
    ty = y0 + h / 2 - (by + bh / 2) * scale
    if dark:
        tile = '<rect x="20" y="20" width="472" height="472" rx="118" fill="#151827"/>'
        ring = ('<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2ee59d"/>'
                '<stop offset=".5" stop-color="#22b8e6"/><stop offset="1" stop-color="#8b5cf6"/></linearGradient>')
        cloud = 'fill="#ecebff"'
        badge = (f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="{h / 2}" fill="#f4f2ff" '
                 f'stroke="url(#b)" stroke-width="14"/>')
        badge_grad = ('<linearGradient id="b" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#a855f7"/>'
                      '<stop offset="1" stop-color="#22d3ee"/></linearGradient>')
        ink = "#151827"
    else:
        tile = ('<linearGradient id="t" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f6f2ff"/>'
                '<stop offset=".55" stop-color="#eaf6ff"/><stop offset="1" stop-color="#fff1f7"/></linearGradient>'
                '<rect x="20" y="20" width="472" height="472" rx="118" fill="url(#t)" stroke="#7c5cff" '
                'stroke-opacity=".22" stroke-width="6"/>')
        ring = ('<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7c5cff"/>'
                '<stop offset=".55" stop-color="#4f8bff"/><stop offset="1" stop-color="#22b8e6"/></linearGradient>')
        cloud = 'fill="#ffffff" stroke="#c9d6f5" stroke-width="6"'
        badge = (f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="{h / 2}" fill="url(#b)" '
                 f'stroke="#ffffff" stroke-width="10"/>')
        badge_grad = ('<linearGradient id="b" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#6d4dff"/>'
                      '<stop offset="1" stop-color="#1590c9"/></linearGradient>')
        ink = "#ffffff"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">\n'
        f'  <!-- {ICON_NAME}: dock icon with the current temperature ({"dark" if dark else "light"}), written by the app -->\n'
        f'  <defs>{ring}<linearGradient id="s" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fde68a"/>'
        f'<stop offset="1" stop-color="#fb923c"/></linearGradient>{badge_grad}</defs>\n'
        f'  {tile}\n'
        '  <g transform="translate(256 168) scale(.62) translate(-256 -256)">\n'
        '    <g fill="none" stroke="url(#g)" stroke-linecap="round">\n'
        '      <circle cx="256" cy="256" r="148" stroke-width="30"/>\n'
        '      <path d="M256 70v52M256 390v52M70 256h52M390 256h52" stroke-width="30"/>\n'
        '    </g>\n'
        '    <g transform="translate(256 262) scale(.84) translate(-256 -262)">\n'
        '      <circle cx="226" cy="222" r="60" fill="url(#s)"/>\n'
        f'      <path d="M190 330h146a42 42 0 0 0 3-84 58 58 0 0 0-110-8 45 45 0 0 0-39 92z" {cloud}/>\n'
        '    </g>\n'
        '  </g>\n'
        f'  {badge}\n'
        f'  <path transform="translate({tx:.2f} {ty:.2f}) scale({scale:.4f})" fill="{ink}" d="{d}"/>\n'
        '</svg>\n')


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp-{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def _touch_theme(d):
    """Make the shell notice the changed icon (it re-reads the theme when the folders change)."""
    for p in (d, os.path.dirname(d), os.path.dirname(os.path.dirname(d))):
        try:
            os.utime(p)
        except OSError:
            pass


class DockIcon(QObject):
    """Follows the backend's current temperature and the system light/dark (System.dark)."""

    def __init__(self, backend, system, font_family="Outfit", parent=None):
        super().__init__(parent)
        self.backend, self.system, self.family = backend, system, font_family
        self._shown = None              # (text, dark) on the icon now
        self._written = 0.0
        backend.changed.connect(self.update)
        backend.settingsChanged.connect(self.update)
        system.darkChanged.connect(self.update)

    def _temp(self):
        cur = (self.backend.view or {}).get("current") or {}
        if cur.get("tempRaw") is None:
            return None
        return f'{cur.get("temp")}°'

    @Slot()
    def update(self):
        try:
            if not self.backend.dockTemp:
                if self._shown is not None:
                    self.restore()
                return
            text = self._temp()
            if text is None:
                return                  # keep what is there until there is data
            dark = bool(self.system.dark)
            if (text, dark) == self._shown and time.time() - self._written < REWRITE_AFTER:
                return
            for variant in (False, True):
                _write(os.path.join(state_dir(), f"dock-{'dark' if variant else 'light'}.svg"),
                       build_svg(text, variant, self.family))
            _write(os.path.join(icon_dir(), ICON_NAME + ".svg"), build_svg(text, dark, self.family))
            _touch_theme(icon_dir())
            self._shown, self._written = (text, dark), time.time()
        except OSError as e:
            log.info("dock icon not written: %s", e)

    @Slot()
    def restore(self):
        """The plain light/dark icon (app quits or the option is turned off)."""
        for v in ("light", "dark"):
            try:
                os.remove(os.path.join(state_dir(), f"dock-{v}.svg"))
            except OSError:
                pass
        src = os.path.join(data_root(), "icons", "hicolor", "scalable", "apps",
                           f"{ICON_NAME}-{'dark' if self.system.dark else 'light'}.svg")
        try:
            with open(src, encoding="utf-8") as f:
                _write(os.path.join(icon_dir(), ICON_NAME + ".svg"), f.read())
            _touch_theme(icon_dir())
        except OSError as e:
            log.info("plain dock icon not restored: %s", e)
        self._shown = None
