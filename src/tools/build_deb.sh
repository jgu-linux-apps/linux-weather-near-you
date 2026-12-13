#!/bin/bash
# Build linux-weather-near-you_<version>_all.deb into ./dist (run from anywhere).
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' weathernear/version.py)
PKG=linux-weather-near-you
APP_ID=com.jgu.LinuxWeatherNearYou
ROOT=$(mktemp -d)/${PKG}_${VERSION}_all
SHARE=$ROOT/usr/share/$PKG

# Qt tests open windows: keep them off the real session bus (no tray/notifications reach gnome-shell)
if command -v dbus-run-session >/dev/null; then dbus-run-session -- python3 -m unittest discover -s tests -q; else python3 -m unittest discover -s tests -q; fi

mkdir -p "$ROOT/DEBIAN" "$ROOT/usr/bin" "$SHARE" "$ROOT/usr/share/applications" \
         "$ROOT/usr/share/icons/hicolor/scalable/apps" "$ROOT/usr/share/doc/$PKG"

cp -r weathernear qml icons data fonts "$SHARE/"
find "$SHARE" -name "__pycache__" -prune -exec rm -rf {} +
install -m 755 linux-weather-near-you "$ROOT/usr/bin/$PKG"
install -m 644 "packaging/$APP_ID.desktop" "$ROOT/usr/share/applications/"
# the dock/menu icon follows light/dark also while the app is closed (session autostart helper)
install -d "$ROOT/usr/lib/$PKG" "$ROOT/etc/xdg/autostart"
install -m 755 packaging/icon-watch.sh "$ROOT/usr/lib/$PKG/icon-watch.sh"
install -m 644 "packaging/$PKG-icon.desktop" "$ROOT/etc/xdg/autostart/$PKG-icon.desktop"
install -m 644 icons/hicolor/scalable/apps/*.svg "$ROOT/usr/share/icons/hicolor/scalable/apps/"
# GNOME Shell extension: the desktop widget (reads the snapshot the app writes, never goes online)
WIDGET_UUID=weather-near-you-widget@jgu
WIDGET_DIR="$ROOT/usr/share/gnome-shell/extensions/$WIDGET_UUID"
install -d "$WIDGET_DIR/lib" "$WIDGET_DIR/schemas"
install -m 644 widget-extension/extension.js widget-extension/prefs.js widget-extension/stylesheet.css "$WIDGET_DIR/"
install -m 644 widget-extension/lib/*.js "$WIDGET_DIR/lib/"
install -m 644 widget-extension/schemas/*.gschema.xml "$WIDGET_DIR/schemas/"
sed "s/\"version-name\": \"[^\"]*\"/\"version-name\": \"$VERSION\"/" widget-extension/metadata.json > "$WIDGET_DIR/metadata.json"
chmod 644 "$WIDGET_DIR/metadata.json"
glib-compile-schemas "$WIDGET_DIR/schemas"
install -m 644 README.md "$ROOT/usr/share/doc/$PKG/README.md"
install -m 644 packaging/copyright "$ROOT/usr/share/doc/$PKG/copyright"
install -m 644 LICENSE "$ROOT/usr/share/doc/$PKG/LICENSE"

SIZE=$(du -sk "$ROOT/usr" | cut -f1)
cat > "$ROOT/DEBIAN/control" <<EOF
Package: $PKG
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Installed-Size: $SIZE
Depends: python3 (>= 3.10), python3-gi, gir1.2-glib-2.0, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtnetwork, python3-pyside6.qtqml, python3-pyside6.qtquick, python3-pyside6.qtquickcontrols2, qml6-module-qtquick, qml6-module-qtqml, qml6-module-qtqml-workerscript, qml6-module-qtquick-controls, qml6-module-qtquick-templates, qml6-module-qtquick-layouts, qml6-module-qtquick-shapes, qml6-module-qtquick-effects, qml6-module-qtquick-window, qt6-svg-plugins, tzdata
Recommends: geoclue-2.0, qt6-wayland, gir1.2-ayatanaappindicator3-0.1, gir1.2-gtk-3.0, pkexec | policykit-1
Maintainer: JGu <noreply@github.com>
Homepage: https://github.com/jgu-linux-apps/linux-weather-near-you
Description: Weather Near You - weather for your exact location
 Current weather, 48-hour and 14-day forecast for your real coordinates
 (GeoClue), not for the nearest big city. Shows how accurate your location
 is and lets you pick a place by hand, search by name or enter coordinates.
 Data from Open-Meteo (CC BY 4.0) with the source and fetch time next to it;
 works offline with the last data. Aurora light/dark look, Polish and
 English interface. Includes a GNOME Shell desktop widget
 (weather-near-you-widget@jgu): a small, medium or large weather card on the
 desktop that shows what the app last fetched; enable it in Extensions.
 Created by: JGu. Supported by Claude.
EOF

cat > "$ROOT/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
exit 0
EOF
cp "$ROOT/DEBIAN/postinst" "$ROOT/DEBIAN/postrm"
chmod 755 "$ROOT/DEBIAN/postinst" "$ROOT/DEBIAN/postrm"

mkdir -p dist
dpkg-deb --root-owner-group --build "$ROOT" "dist/${PKG}_${VERSION}_all.deb"
echo "Built dist/${PKG}_${VERSION}_all.deb"
