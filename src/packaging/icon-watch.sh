#!/bin/sh
# Linux Weather Near You (Pogoda Blisko Ciebie): small background helper that keeps the app icon (dock, menu) in step with the system
# light/dark theme, also while the app is closed. It does nothing else and does not start the app.
# The light or dark variant is copied to ~/.local/share/icons/hicolor/scalable/apps/linux-weather-near-you.svg
# (wins over /usr/share).
ID=linux-weather-near-you
SRC=/usr/share/icons/hicolor/scalable/apps
[ -f "$SRC/$ID-dark.svg" ] && [ -f "$SRC/$ID-light.svg" ] || exit 0
DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"

is_dark() {
    case "$(gsettings get org.gnome.desktop.interface color-scheme 2>/dev/null)" in *dark*) return 0 ;; esac
    case "$(gsettings get org.gnome.desktop.interface gtk-theme 2>/dev/null)" in *-dark*|*-Dark*) return 0 ;; esac
    return 1
}

# While the app runs it keeps both variants of its "temperature on the icon" here (rewritten every
# 30 min); older than 90 min means the app is gone (crash), so the plain icon is used again.
STATE="${XDG_DATA_HOME:-$HOME/.local/share}/$ID"

apply() {
    if is_dark; then v=dark; else v=light; fi
    src="$SRC/$ID-$v.svg"
    if [ -f "$STATE/dock-$v.svg" ] && [ -n "$(find "$STATE/dock-$v.svg" -mmin -90 2>/dev/null)" ]; then
        src="$STATE/dock-$v.svg"
    fi
    cmp -s "$src" "$DIR/$ID.svg" 2>/dev/null && return 0
    mkdir -p "$DIR" && cp "$src" "$DIR/$ID.svg.tmp" && mv -f "$DIR/$ID.svg.tmp" "$DIR/$ID.svg"
    touch "$DIR" "$DIR/.." "$DIR/../.." 2>/dev/null || true  # make the shell re-read the icon theme
}

apply
( while sleep 600; do apply; done ) &       # drops a stale temperature icon after a crash
gsettings monitor org.gnome.desktop.interface 2>/dev/null | while read -r line; do
    case "$line" in *color-scheme*|*gtk-theme*) apply ;; esac
done
