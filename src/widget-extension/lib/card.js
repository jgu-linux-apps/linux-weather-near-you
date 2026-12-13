// SPDX-License-Identifier: GPL-3.0-or-later
// The widget card, built from St widgets. One builder per size; each returns the card's content
// for a presented snapshot (lib/snapshot.js present()). Colours live in stylesheet.css.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import Cairo from 'cairo';

import * as Snapshot from './snapshot.js';

const ARROWS = ['↑', '↗', '→', '↘', '↓', '↙', '←', '↖'];

/** Wind arrow pointing where the wind blows (it comes FROM windDeg). */
export function windArrow(deg) {
    if (deg === null || deg === undefined)
        return '';
    return ARROWS[Math.round(((deg + 180) % 360) / 45) % 8];
}

function label(text, style, props = {}) {
    return new St.Label({text: text ?? '', style_class: style, y_align: Clutter.ActorAlign.CENTER, ...props});
}

function weatherIcon(dir, name, size) {
    const path = GLib.build_filenamev([dir, `${name}.svg`]);
    const file = Gio.File.new_for_path(GLib.file_test(path, GLib.FileTest.EXISTS) ? path
        : GLib.build_filenamev([dir, 'clouds.svg']));
    return new St.Icon({gicon: new Gio.FileIcon({file}), icon_size: size, style_class: 'wny-wicon'});
}

function placeRow(v, extra) {
    const row = new St.BoxLayout({style_class: 'wny-place-row', x_expand: true});
    row.add_child(new St.Icon({icon_name: 'mark-location-symbolic', icon_size: 12, style_class: 'wny-pin'}));
    row.add_child(label(v.place, 'wny-place'));
    if (extra)
        row.add_child(label(` · ${extra}`, 'wny-f3 wny-place-extra'));
    row.add_child(new St.Widget({x_expand: true}));
    if (v.stale)
        row.add_child(label(`⏱ ${v.staleText}`, 'wny-stale'));
    return row;
}

function nowMeta(v) {
    const meta = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'wny-meta', x_expand: true,
        x_align: Clutter.ActorAlign.END, y_align: Clutter.ActorAlign.CENTER});
    const right = {x_align: Clutter.ActorAlign.END};
    meta.add_child(label(v.condition, 'wny-cond', right));
    if (v.feels)
        meta.add_child(label(v.feels, 'wny-f2 wny-small', right));
    const line = new St.BoxLayout({x_align: Clutter.ActorAlign.END});
    if (v.wind)
        line.add_child(label(`${windArrow(v.windDeg)} ${v.wind}`.trim(), 'wny-wind wny-small'));
    if (v.precip)
        line.add_child(label(`   ☂ ${v.precip}`, 'wny-rain wny-small'));
    meta.add_child(line);
    return meta;
}

function nowRow(v, iconSize, tempClass) {
    const row = new St.BoxLayout({style_class: 'wny-now'});
    row.add_child(weatherIcon(v.iconDir, v.icon, iconSize));
    row.add_child(label(`${v.temp}°`, `wny-temp ${tempClass}`));
    row.add_child(nowMeta(v));
    return row;
}

function footer(v) {
    const row = new St.BoxLayout({style_class: 'wny-foot'});
    row.add_child(label(v.provider, 'wny-f3 wny-tiny'));
    row.add_child(new St.Widget({x_expand: true}));
    row.add_child(label(v.updated, 'wny-f3 wny-tiny'));
    return row;
}

function dayStrip(v, n) {
    const strip = new St.BoxLayout({style_class: 'wny-days', x_expand: true});
    for (const d of v.days.slice(0, n)) {
        const col = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, x_expand: true, style_class: 'wny-day'});
        const c = {x_align: Clutter.ActorAlign.CENTER};
        col.add_child(label(d.label, 'wny-f2 wny-day-name', c));
        const ic = weatherIcon(v.iconDir, d.icon, 36);
        ic.x_align = Clutter.ActorAlign.CENTER;
        col.add_child(ic);
        col.add_child(label(`${d.hi}°`, 'wny-hi wny-day-hi', c));
        col.add_child(label(`${d.lo}°`, 'wny-f2 wny-day-lo', c));
        col.add_child(label(d.precip, `wny-tiny ${d.snowy ? 'wny-accent' : 'wny-rain'}`, c));
        strip.add_child(col);
    }
    return strip;
}

export function buildMedium(v) {
    const box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'wny-body wny-medium'});
    box.add_child(placeRow(v, v.strings.now ? v.strings.now.toLowerCase() : ''));
    box.add_child(nowRow(v, 72, 'wny-temp-m'));
    box.add_child(dayStrip(v, 5));
    box.add_child(footer(v));
    return box;
}

export function buildNoData(text) {
    const box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'wny-body wny-nodata'});
    box.add_child(label(text, 'wny-f2 wny-small', {x_expand: true}));
    return box;
}

// colours of the chart (Cairo cannot read the stylesheet): the app's Theme.qml values
const CHART = {
    light: {temp: [1, 0.478, 0.271], rain: [0.231, 0.510, 0.965], snow: [0.435, 0.498, 0.941], label: [0.12, 0.10, 0.23, 0.5]},
    dark: {temp: [0.984, 0.573, 0.235], rain: [0.376, 0.647, 0.980], snow: [0.780, 0.843, 1], label: [0.925, 0.92, 1, 0.5]},
};

function setRgb(cr, c, a = 1) {
    cr.setSourceRGBA(c[0], c[1], c[2], c.length > 3 ? c[3] : a);
}

function text(cr, t, x, y, align) {
    const ext = cr.textExtents(t);
    const dx = align === 'start' ? 0 : align === 'end' ? -ext.xAdvance : -ext.xAdvance / 2;
    cr.moveTo(x + dx, y);
    cr.showText(t);
}

/** The 24-hour temperature line with precipitation bars (large card). */
function chartArea(v, width, height) {
    const area = new St.DrawingArea({width, height, style_class: 'wny-chart'});
    const geo = Snapshot.chart(v.hours, width, height);
    const col = v.dark ? CHART.dark : CHART.light;
    area.connect('repaint', a => {
        const cr = a.get_context();
        try {
            if (!geo)
                return;
            for (const b of geo.bars) {
                setRgb(cr, b.snow ? col.snow : col.rain, 0.75);
                cr.rectangle(b.x, b.y, b.w, b.h);
                cr.fill();
            }
            const pts = geo.points;
            const fill = new Cairo.LinearGradient(0, 0, 0, geo.base);
            fill.addColorStopRGBA(0, col.temp[0], col.temp[1], col.temp[2], 0.28);
            fill.addColorStopRGBA(1, col.temp[0], col.temp[1], col.temp[2], 0);
            cr.moveTo(pts[0].x, geo.base);
            for (const p of pts)
                cr.lineTo(p.x, p.y);
            cr.lineTo(pts.at(-1).x, geo.base);
            cr.closePath();
            cr.setSource(fill);
            cr.fill();
            cr.moveTo(pts[0].x, pts[0].y);
            for (const p of pts.slice(1))
                cr.lineTo(p.x, p.y);
            setRgb(cr, col.temp);
            cr.setLineWidth(2.4);
            cr.setLineCap(Cairo.LineCap.ROUND);
            cr.setLineJoin(Cairo.LineJoin.ROUND);
            cr.stroke();
            cr.selectFontFace('Ubuntu Sans', Cairo.FontSlant.NORMAL, Cairo.FontWeight.BOLD);
            cr.setFontSize(11);
            setRgb(cr, col.temp);
            for (const l of geo.values)
                text(cr, l.text, l.x, Math.max(11, l.y), l.align);
            cr.selectFontFace('Ubuntu Sans', Cairo.FontSlant.NORMAL, Cairo.FontWeight.NORMAL);
            cr.setFontSize(10);
            setRgb(cr, col.label);
            for (const l of geo.hours)
                text(cr, l.text, l.x, l.y, l.align);
        } finally {
            cr.$dispose();
        }
    });
    return area;
}

/** One line per day: name, icon, low, a low–high bar on a shared scale, high (large card). */
function dayRows(v, n, barWidth) {
    const box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'wny-rows'});
    const days = v.days.slice(0, n);
    const bars = Snapshot.dayBars(days);
    days.forEach((d, i) => {
        const row = new St.BoxLayout({style_class: 'wny-row'});
        row.add_child(label(d.label, 'wny-row-name'));
        row.add_child(weatherIcon(v.iconDir, d.icon, 26));
        row.add_child(label(`${d.lo}°`, 'wny-f2 wny-row-lo', {x_align: Clutter.ActorAlign.END}));
        const track = new St.Widget({layout_manager: new Clutter.FixedLayout(), width: barWidth,
            style_class: 'wny-track', y_align: Clutter.ActorAlign.CENTER});
        const b = bars[i];
        if (b) {
            const x = Math.round(b.a * barWidth);
            track.add_child(new St.Widget({style_class: 'wny-fill', x,
                width: Math.max(6, Math.round((b.b - b.a) * barWidth)), height: 6}));
        }
        row.add_child(track);
        row.add_child(label(`${d.hi}°`, 'wny-hi wny-row-hi'));
        row.add_child(label(d.precip, `wny-tiny wny-row-p ${d.snowy ? 'wny-accent' : 'wny-rain'}`,
            {x_align: Clutter.ActorAlign.END}));
        box.add_child(row);
    });
    return box;
}

export function buildSmall(v) {
    const box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'wny-body wny-small-card'});
    box.add_child(placeRow({...v, stale: false}));
    const row = new St.BoxLayout({style_class: 'wny-now'});
    row.add_child(label(`${v.temp}°`, 'wny-temp wny-temp-s'));
    row.add_child(new St.Widget({x_expand: true}));
    row.add_child(weatherIcon(v.iconDir, v.icon, 64));
    box.add_child(row);
    const cond = label(v.condition, 'wny-cond wny-small-cond');
    cond.clutter_text.line_wrap = true;
    cond.clutter_text.ellipsize = 0;
    box.add_child(cond);
    const hl = new St.BoxLayout({style_class: 'wny-hl'});
    hl.add_child(label(`↑ ${v.hi}°`, 'wny-hi wny-small'));
    hl.add_child(label(`↓ ${v.lo}°`, 'wny-f2 wny-small'));
    box.add_child(hl);
    if (v.stale)
        box.add_child(label(`⏱ ${v.staleText}`, 'wny-stale wny-stale-small', {x_align: Clutter.ActorAlign.START}));
    return box;
}

export function buildLarge(v) {
    const box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'wny-body wny-large'});
    box.add_child(placeRow(v));
    box.add_child(nowRow(v, 68, 'wny-temp-l'));
    box.add_child(chartArea(v, 356, 96));
    box.add_child(dayRows(v, 7, 128));
    box.add_child(footer(v));
    return box;
}

export const BUILDERS = {small: buildSmall, medium: buildMedium, large: buildLarge};
