#!/usr/bin/env bash
# Runs inside the private D-Bus session started by run.sh. Do not run directly.
set -uo pipefail
OUT=$1; HERE=$2
case "$DBUS_SESSION_BUS_ADDRESS" in *"/run/user/$(id -u)/bus"*) echo "real session bus, refusing" >&2; exit 3;; esac
SNAP="$XDG_CACHE_HOME/linux-weather-near-you/widget.json"
SCHEMAS="$OUT/data/gnome-shell/extensions/weather-near-you-widget@jgu/schemas"
KEY="org.gnome.shell.extensions.weather-near-you-widget"
gs() { GSETTINGS_SCHEMA_DIR="$SCHEMAS" gsettings "$@"; }

gsettings set org.gnome.shell disable-user-extensions false
gsettings set org.gnome.shell enabled-extensions "['weather-near-you-widget@jgu', 'wny-test-helper@jgu']"
gsettings set org.gnome.desktop.interface color-scheme default

gnome-shell --headless --wayland --no-x11 --virtual-monitor 1280x720 --wayland-display=wny-test-0 > "$OUT/shell.log" 2>&1 &
cleanup() { kill $(jobs -p) 2>/dev/null; wait 2>/dev/null; }
trap cleanup EXIT
for _ in $(seq 60); do
    gdbus introspect --session -d org.jgu.WnyTest -o /org/jgu/WnyTest >/dev/null 2>&1 && break
    sleep 0.5
done
ev() { gdbus call --session -d org.jgu.WnyTest -o /org/jgu/WnyTest -m org.jgu.WnyTest.Eval "$1" | sed -e "s/^('//" -e "s/',)$//"; }
shot() { sleep 0.6; gdbus call --session -d org.jgu.WnyTest -o /org/jgu/WnyTest -m org.jgu.WnyTest.Screenshot "$OUT/shots/$1.png" >/dev/null; }
step() { echo; echo "== $*"; }
W="const w = Main.extensionManager.lookup('weather-near-you-widget@jgu').stateObj;"
texts="const t = []; const walk = a => { if (a instanceof St.Label && a.text) t.push(a.text); a.get_children().forEach(walk); }; walk(w._actor);"

step "shell up, widget enabled, no snapshot yet"
ev "Main.overview.hide(); return Main.extensionManager.lookup('weather-near-you-widget@jgu').state"
sleep 1
ev "$W $texts return {cls: w._actor.style_class, texts: t, inBg: w._actor.get_parent() === Main.layoutManager._backgroundGroup}"
shot 01-nodata

step "the app writes a snapshot -> the card shows it (folder watch)"
python3 "$HERE/make_snapshot.py" "$SNAP" "Kraków" pl >/dev/null
sleep 2
ev "$W $texts return {cls: w._actor.style_class, x: w._actor.x, y: w._actor.y, w: w._actor.width, h: w._actor.height, texts: t}"
shot 02-medium-light

step "dark system style -> dark card"
gsettings set org.gnome.desktop.interface color-scheme prefer-dark
sleep 1
ev "$W return w._actor.style_class"
shot 03-medium-dark

step "the file is replaced (another place, data 3 h old) -> new place + age badge"
python3 "$HERE/make_snapshot.py" "$SNAP" "Nowy Targ" pl 3 >/dev/null
sleep 2
ev "$W $texts return t.slice(0, 6)"
shot 04-stale

step "saved position is used and kept inside the screen"
gs set $KEY position "(700, 300)"
sleep 1
ev "$W return [w._actor.x, w._actor.y]"
gs set $KEY position "(5000, 5000)"
sleep 1
ev "$W return [w._actor.x, w._actor.y, w._actor.width, w._actor.height]"
gs set $KEY position "(-1, -1)"

step "a new background actor (wallpaper change) -> the card stays on top"
ev "$W const g = Main.layoutManager._backgroundGroup; const x = new St.Widget(); g.add_child(x); const top = g.get_last_child() === w._actor; x.destroy(); return top"

step "a damaged file -> no-data card, no crash"
echo '{broken' > "$SNAP.tmp" && mv "$SNAP.tmp" "$SNAP"
sleep 2
ev "$W $texts return {cls: w._actor.style_class, texts: t}"

step "stage 3: every size, light and dark"
python3 "$HERE/make_snapshot.py" "$SNAP" "Kraków" pl >/dev/null
gs reset $KEY position
sleep 1
for scheme in default prefer-dark; do
    gsettings set org.gnome.desktop.interface color-scheme $scheme
    for size in small medium large; do
        gs set $KEY size $size
        sleep 1
        ev "$W return {size: '$size', scheme: '$scheme', cls: w._actor.style_class, w: w._actor.width, h: w._actor.height}"
        shot "10-$size-$scheme"
    done
done

step "large card: chart and 7 day rows"
ev "$W const t = []; const walk = a => { if (a instanceof St.DrawingArea) t.push(['chart', a.width, a.height]); if ((a.style_class || '').includes('wny-row') && !(a.style_class || '').includes('wny-rows') && a instanceof St.BoxLayout) t.push('row'); a.get_children().forEach(walk); }; walk(w._actor); return t"

step "right click -> menu with sizes, open, settings; pick Small"
ev "$W w._toggleMenu(); return {open: w._menu.isOpen, items: w._menu._getMenuItems().map(i => [i.label?.text ?? '-', i._ornament ?? null])}"
shot 20-menu
ev "$W const it = w._menu._getMenuItems().find(i => i.label?.text === 'Mały'); it.activate(Clutter.get_current_event()); return true"
sleep 1
ev "$W return {size: w._settings.get_string('size'), open: w._menu.isOpen, cls: w._actor.style_class}"

step "glass opacity 50 %"
gs set $KEY opacity 50
sleep 1
ev "$W return w._actor.get_style()"
shot 21-opacity-50
gs set $KEY opacity 100
sleep 1
ev "$W return w._actor.get_style()"

step "settings window"
gs set $KEY size large
gnome-extensions prefs weather-near-you-widget@jgu
sleep 5
ev "return global.get_window_actors().map(a => a.meta_window.get_title())"
shot 22-prefs
ev "for (const a of global.get_window_actors()) a.meta_window.delete(global.get_current_time()); return true"
sleep 1

step "tray menu: untick Desktop widget -> the extension switches off, the card goes"
gs set $KEY size medium
GDK_BACKEND=wayland WAYLAND_DISPLAY=wny-test-0 python3 "$HERE/tray_toggle.py" off 2>"$OUT/tray_toggle.err"
sleep 1
ev "return {state: Main.extensionManager.lookup('weather-near-you-widget@jgu').state, cards: Main.layoutManager._backgroundGroup.get_children().filter(a => (a.style_class || '').includes('wny-card')).length}"
gsettings get org.gnome.shell enabled-extensions
step "tray menu: tick it again -> the card is back"
GDK_BACKEND=wayland WAYLAND_DISPLAY=wny-test-0 python3 "$HERE/tray_toggle.py" on 2>>"$OUT/tray_toggle.err"
sleep 1
ev "return {state: Main.extensionManager.lookup('weather-near-you-widget@jgu').state, cards: Main.layoutManager._backgroundGroup.get_children().filter(a => (a.style_class || '').includes('wny-card')).length}"

step "disable -> card gone; enable again"
gnome-extensions disable weather-near-you-widget@jgu
sleep 1
ev "return Main.layoutManager._backgroundGroup.get_children().filter(a => (a.style_class || '').includes('wny-card')).length"
python3 "$HERE/make_snapshot.py" "$SNAP" "Kraków" pl >/dev/null
gnome-extensions enable weather-near-you-widget@jgu
sleep 1
ev "$W $texts return t.slice(0, 3)"

step "shell errors"
grep -i -E "weather|wny|JS ERROR|TypeError|already disposed|allocate a size|Error" "$OUT/shell.log" | head -20
echo "== done"
