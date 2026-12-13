// SPDX-License-Identifier: GPL-3.0-or-later
// Weather Near You widget (weather-near-you-widget@jgu): a weather card on the desktop, under the
// windows. It never goes online and never sees the location: it only reads the snapshot that the
// Weather Near You app writes after each update (~/.cache/linux-weather-near-you/widget.json).
// Part of the JGu Linux Apps series. Created by: JGu. Supported by Claude.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

import * as Snapshot from './lib/snapshot.js';
import * as Card from './lib/card.js';

const APP_ID = 'com.jgu.LinuxWeatherNearYou.desktop';
const TICK_SECONDS = 60;
const DRAG_THRESHOLD = 4;
// used before the app has written its first snapshot (later the snapshot brings the app's strings)
const FALLBACK = {
    pl: {nodata: 'Uruchom Pogodę Blisko Ciebie, aby zobaczyć pogodę', open: 'Otwórz Pogodę Blisko Ciebie',
        size: 'Rozmiar', small: 'Mały', medium: 'Średni', large: 'Duży', settings: 'Ustawienia widżetu'},
    en: {nodata: 'Start Weather Near You to see the weather', open: 'Open Weather Near You',
        size: 'Size', small: 'Small', medium: 'Medium', large: 'Large', settings: 'Widget settings'},
};
// the card's glass at 100 %: [start, end] RGBA of the gradient (the same as stylesheet.css)
const GLASS = {
    light: [[255, 255, 255, 0.74], [238, 234, 255, 0.66]],
    dark: [[40, 30, 78, 0.66], [16, 24, 44, 0.62]],
};

function snapshotPath() {
    return GLib.build_filenamev([GLib.get_user_cache_dir(), 'linux-weather-near-you', 'widget.json']);
}

function systemLang() {
    return GLib.get_language_names().some(l => l.startsWith('pl')) ? 'pl' : 'en';
}

export default class WeatherWidgetExtension extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._iface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._snap = null;
        this._mtime = 0;

        this._actor = new St.Bin({style_class: 'wny-card', reactive: true, track_hover: true,
            x_expand: false, y_expand: false});
        this._actor.connect('button-press-event', (a, e) => this._onPress(e));
        this._group = Main.layoutManager._backgroundGroup;
        this._group.add_child(this._actor);
        // a new wallpaper or monitor adds background actors on top: keep the card above them
        this._childAdded = this._group.connect('child-added', () =>
            this._group.set_child_above_sibling(this._actor, null));

        this._signals = [
            [this._settings, this._settings.connect('changed', () => this._render())],
            [this._iface, this._iface.connect('changed::color-scheme', () => this._applyTheme())],
            [Main.layoutManager, Main.layoutManager.connect('monitors-changed', () => this._render())],
        ];
        this._buildMenu();
        // after a suspend the 60 s tick may still be far away: update "now" and the age at once
        this._sleepId = Gio.DBus.system.signal_subscribe('org.freedesktop.login1', 'org.freedesktop.login1.Manager',
            'PrepareForSleep', '/org/freedesktop/login1', null, Gio.DBusSignalFlags.NONE,
            (conn, sender, path, iface, signal, params) => {
                if (!params.deepUnpack()[0]) {
                    this._load();
                    this._render();
                }
            });

        this._file = Gio.File.new_for_path(snapshotPath());
        this._watch();
        this._tick = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, TICK_SECONDS, () => {
            this._load();
            this._render();
            return GLib.SOURCE_CONTINUE;
        });
        this._applyTheme();
        this._load();
        this._render();
    }

    disable() {
        this._endDrag();
        if (this._sleepId)
            Gio.DBus.system.signal_unsubscribe(this._sleepId);
        this._sleepId = 0;
        this._menu?.destroy();
        this._menu = this._menuManager = null;
        if (this._tick)
            GLib.source_remove(this._tick);
        if (this._debounce)
            GLib.source_remove(this._debounce);
        this._tick = this._debounce = 0;
        this._monitor?.cancel();
        this._monitor = null;
        for (const [obj, id] of this._signals ?? [])
            obj.disconnect(id);
        this._signals = null;
        if (this._childAdded)
            this._group.disconnect(this._childAdded);
        this._childAdded = 0;
        this._actor?.destroy();
        this._actor = null;
        this._settings = this._iface = this._file = this._snap = this._group = null;
    }

    _watch() {
        // a monitor on the file itself: GLib keeps watching while the file or its folder is
        // missing (the app has not run yet) and reports the app's write + rename as a change
        try {
            this._monitor = this._file.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, null);
            this._monitor.connect('changed', () => {
                if (this._debounce)
                    GLib.source_remove(this._debounce);
                this._debounce = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 300, () => {
                    this._debounce = 0;
                    this._load();
                    this._render();
                    return GLib.SOURCE_REMOVE;
                });
            });
        } catch (e) {
            console.warn(`weather widget: cannot watch ${this._file.get_path()}: ${e.message}`);
        }
    }

    _load() {
        try {
            const info = this._file.query_info('time::modified', Gio.FileQueryInfoFlags.NONE, null);
            const mtime = info.get_modification_date_time()?.to_unix() ?? 0;
            if (mtime === this._mtime && this._snap)
                return;
            const [, bytes] = this._file.load_contents(null);
            this._snap = Snapshot.parse(new TextDecoder().decode(bytes));
            this._mtime = mtime;
        } catch (e) {
            if (!e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.NOT_FOUND))
                console.warn(`weather widget: ${e.message}`);
            this._snap = null;
            this._mtime = 0;
        }
    }

    _dark() {
        return this._iface.get_string('color-scheme') === 'prefer-dark';
    }

    _applyTheme() {
        const dark = this._dark();
        this._actor.remove_style_class_name(dark ? 'wny-light' : 'wny-dark');
        this._actor.add_style_class_name(dark ? 'wny-dark' : 'wny-light');
        // glass opacity from the settings (100 % = the designed look)
        const k = Math.min(100, Math.max(30, this._settings.get_int('opacity'))) / 100;
        const [a, b] = GLASS[dark ? 'dark' : 'light'];
        const rgba = c => `rgba(${c[0]}, ${c[1]}, ${c[2]}, ${(c[3] * k).toFixed(3)})`;
        this._actor.set_style(k >= 1 ? null
            : `background-gradient-start: ${rgba(a)}; background-gradient-end: ${rgba(b)};`);
        if (this._lastDark !== undefined && this._lastDark !== dark && this._snap) {
            this._lastDark = dark;
            this._render();                 // the chart's colours are drawn, not styled
        }
        this._lastDark = dark;
    }

    _strings() {
        return {...FALLBACK[systemLang()], ...(this._snap?.strings ?? {})};
    }

    _render() {
        if (!this._actor)
            return;
        const now = Math.floor(Date.now() / 1000);
        const local = GLib.DateTime.new_now_local();
        const today = local.format('%Y-%m-%d');
        const hhmm = t => GLib.DateTime.new_from_unix_local(t).format('%H:%M');
        const v = Snapshot.present(this._snap, now, today, hhmm);
        const size = this._settings.get_string('size');
        let content;
        if (v) {
            v.dark = this._dark();
            const build = Card.BUILDERS[size] ?? Card.BUILDERS.medium;
            content = build(v);
        } else {
            content = Card.buildNoData(this._strings().nodata);
        }
        this._actor.set_child(content);
        this._actor.set_style_class_name(`wny-card wny-size-${v ? size : 'nodata'}`);
        this._applyTheme();
        this._position();
    }

    /** The work area of the monitor holding point p (else the primary monitor's). */
    _workArea(p) {
        const lm = Main.layoutManager;
        const areas = lm.monitors.map((m, i) => lm.getWorkAreaForMonitor(i));
        return Snapshot.areaFor(p, areas, lm.primaryIndex);
    }

    _position() {
        const [, , w, h] = this._actor.get_preferred_size();     // natural width and height
        const [x, y] = this._settings.get_value('position').deepUnpack();
        const p = Snapshot.place({x, y}, w, h, this._workArea({x, y}));
        this._actor.set_position(p.x, p.y);
    }

    // ---- right-click menu: size, open the app, settings ----
    _buildMenu() {
        this._menu = new PopupMenu.PopupMenu(this._actor, 0.5, St.Side.TOP);
        this._menu.actor.add_style_class_name('wny-menu');
        Main.uiGroup.add_child(this._menu.actor);
        this._menu.actor.hide();
        this._menuManager = new PopupMenu.PopupMenuManager(this._actor);
        this._menuManager.addMenu(this._menu);
    }

    _fillMenu() {
        const S = this._strings();
        this._menu.removeAll();
        const title = new PopupMenu.PopupMenuItem(S.size, {reactive: false});
        title.label.add_style_class_name('wny-menu-title');
        this._menu.addMenuItem(title);
        const current = this._settings.get_string('size');
        for (const size of ['small', 'medium', 'large']) {
            const item = this._menu.addAction(S[size], () => this._settings.set_string('size', size));
            item.setOrnament(size === current ? PopupMenu.Ornament.CHECK : PopupMenu.Ornament.NO_DOT);
        }
        this._menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._menu.addAction(S.open, () => this._openApp());
        this._menu.addAction(S.settings, () => this.openPreferences());
    }

    _toggleMenu() {
        if (this._menu.isOpen) {
            this._menu.close();
            return;
        }
        this._fillMenu();
        this._menu.open();
    }

    // ---- drag to move, click to open the app ----
    _onPress(event) {
        const button = event.get_button();
        if (button === Clutter.BUTTON_SECONDARY) {
            this._toggleMenu();
            return Clutter.EVENT_STOP;
        }
        if (button !== Clutter.BUTTON_PRIMARY)
            return Clutter.EVENT_PROPAGATE;
        const [px, py] = event.get_coords();
        this._drag = {px, py, ax: this._actor.x, ay: this._actor.y, moved: false};
        this._grab = global.stage.grab(this._actor);
        this._dragIds = [
            this._actor.connect('motion-event', (a, e) => this._onMotion(e)),
            this._actor.connect('button-release-event', (a, e) => this._onRelease(e)),
        ];
        return Clutter.EVENT_STOP;
    }

    _onMotion(event) {
        if (!this._drag)
            return Clutter.EVENT_PROPAGATE;
        const [x, y] = event.get_coords();
        const dx = x - this._drag.px, dy = y - this._drag.py;
        if (!this._drag.moved && Math.hypot(dx, dy) < DRAG_THRESHOLD)
            return Clutter.EVENT_STOP;
        this._drag.moved = true;
        const want = {x: this._drag.ax + dx, y: this._drag.ay + dy};
        const p = Snapshot.place(want, this._actor.width, this._actor.height, this._workArea({x, y}));
        this._actor.set_position(p.x, p.y);
        return Clutter.EVENT_STOP;
    }

    _onRelease() {
        const drag = this._drag;
        this._endDrag();
        if (!drag)
            return Clutter.EVENT_PROPAGATE;
        if (drag.moved)
            this._settings.set_value('position', new GLib.Variant('(ii)', [this._actor.x, this._actor.y]));
        else
            this._openApp();
        return Clutter.EVENT_STOP;
    }

    _endDrag() {
        for (const id of this._dragIds ?? [])
            this._actor?.disconnect(id);
        this._dragIds = null;
        this._grab?.dismiss();
        this._grab = null;
        this._drag = null;
    }

    _openApp() {
        const app = Shell.AppSystem.get_default().lookup_app(APP_ID);
        if (app)
            app.activate();
        else
            Main.notify('Weather Near You', 'linux-weather-near-you is not installed');
    }
}
