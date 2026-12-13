#!/usr/bin/env bash
# Runs the weather widget extension in a headless, nested GNOME Shell that cannot touch the real
# session: its own D-Bus session bus, its own config/data/cache dirs, a memory-capped scope
# (2 GB, no swap), started only with >= 4 GB available. Usage: tools/widget-nested/run.sh OUTDIR
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../.." && pwd)
OUT=${1:?output dir}
AVAIL_KB=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
if [ "$AVAIL_KB" -lt $((4 * 1024 * 1024)) ]; then
    echo "Only $((AVAIL_KB / 1024)) MB available, need 4096 MB. Not starting." >&2
    exit 2
fi
rm -rf "$OUT"
mkdir -p "$OUT"/{config,data,cache,state,shots}
# the Wayland socket path must stay under 108 bytes: keep the runtime dir short
RUNTIME=$(mktemp -d "/run/user/$(id -u)/wny-test.XXXXXX")
chmod 700 "$RUNTIME"
ln -s "$RUNTIME" "$OUT/runtime"
EXT="$OUT/data/gnome-shell/extensions"
mkdir -p "$EXT"
cp -r "$SRC/widget-extension" "$EXT/weather-near-you-widget@jgu"
glib-compile-schemas "$EXT/weather-near-you-widget@jgu/schemas"
cp -r "$HERE/wny-test-helper@jgu" "$EXT/"

trap 'for _ in 1 2 3 4 5; do rm -rf "$RUNTIME" 2>/dev/null && break; sleep 1; done' EXIT
systemd-run --user --scope --quiet -p MemoryMax=2G -p MemorySwapMax=0 \
    env -u WAYLAND_DISPLAY -u DISPLAY \
    HOME="$OUT" XDG_CONFIG_HOME="$OUT/config" XDG_DATA_HOME="$OUT/data" XDG_CACHE_HOME="$OUT/cache" \
    XDG_STATE_HOME="$OUT/state" XDG_RUNTIME_DIR="$RUNTIME" GSETTINGS_BACKEND=keyfile \
    dbus-run-session -- bash "$HERE/inner.sh" "$OUT" "$HERE"
