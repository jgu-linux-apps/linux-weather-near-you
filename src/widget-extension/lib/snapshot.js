// SPDX-License-Identifier: GPL-3.0-or-later
// The widget's data: the app's snapshot (~/.cache/linux-weather-near-you/widget.json, written by
// weathernear/widget.py) turned into what one card shows at a given moment. Pure functions, no
// GNOME Shell imports, so they run under plain gjs in tests (tests/test-widget-extension.js).

export const FORMAT = 1;
export const FRESH_CURRENT = 3600;      // the app's "current" block is used up to 1 h after the fetch
export const STALE_AFTER = 2 * 3600;    // same as the app (present.STALE_AFTER): show the age badge
export const DASH = '—';

/** The parsed snapshot, or null when the file is missing, damaged or of an unknown format. */
export function parse(text) {
    if (!text)
        return null;
    try {
        const s = JSON.parse(text);
        if (!s || s.format !== FORMAT || !Array.isArray(s.hours) || !Array.isArray(s.days) || !s.current)
            return null;
        return s;
    } catch (e) {
        return null;
    }
}

/** A temperature as the app writes it: rounded, no "−0", a real minus sign. */
export function temp(v) {
    if (v === null || v === undefined || Number.isNaN(v))
        return DASH;
    let n = Math.round(v);
    if (Object.is(n, -0))
        n = 0;
    return String(n).replace('-', '−');
}

/** An amount with one decimal, a comma in Polish, nothing for "none". */
export function amount(v, lang) {
    if (!v || v < 0.05)
        return '';
    const s = v >= 10 ? String(Math.round(v)) : v.toFixed(1);
    return lang === 'pl' ? s.replace('.', ',') : s;
}

export function fill(template, values) {
    return String(template ?? '').replace(/\{(\w+)\}/g, (m, k) => (k in values ? String(values[k]) : m));
}

/** "12 min", "3 h", "2 d" with the app's own strings. */
export function age(seconds, strings) {
    const min = Math.max(1, Math.round(seconds / 60));
    if (min < 60)
        return fill(strings.min, {n: min});
    const h = Math.round(min / 60);
    if (h < 48)
        return fill(strings.h, {n: h});
    return fill(strings.d, {n: Math.round(h / 24)});
}

/** The app's precipitation text ("0,0", "< 0,1", "1,4") says something falls now. */
export function wetNow(text) {
    if (!text || text === DASH)
        return false;
    if (String(text).trim().startsWith('<'))
        return true;
    return parseFloat(String(text).replace(',', '.')) > 0;
}

function hourAt(hours, now) {
    return hours.find(h => h.time <= now && now < h.time + 3600) ?? null;
}

/**
 * What the card shows at `now` (epoch seconds). `today` is the local date "YYYY-MM-DD" and
 * `hhmm` formats an epoch as local "HH:MM" (both from the caller, so tests need no time zone).
 */
export function present(snap, now, today, hhmm = () => '') {
    if (!snap)
        return null;
    const S = snap.strings ?? {};
    const u = snap.units ?? {};
    const fetched = snap.fetched ?? 0;
    const ageSec = Math.max(0, now - fetched);
    const hourNow = hourAt(snap.hours, now);
    // the app's current block is the observation at fetch time; later the forecast hour is closer
    const useCurrent = ageSec <= FRESH_CURRENT || !hourNow;
    const c = snap.current;
    const src = useCurrent ? c : hourNow;
    const days = snap.days.filter(d => d.date >= today);
    const first = days[0] && days[0].date === today ? days[0] : null;
    const upcoming = snap.hours.filter(h => h.time + 3600 > now).slice(0, 25);
    const precipLabel = (mm, cm, lang) => {
        if (cm && cm >= 0.05)
            return `${amount(cm, lang)} ${u.snow ?? 'cm'}`;
        const a = amount(mm, lang);
        return a ? `${a} ${u.precip ?? 'mm'}` : '';
    };
    return {
        place: snap.place || '',
        temp: temp(src.temp),
        unit: u.temp ?? '°C',
        feels: useCurrent && c.feels !== null && c.feels !== undefined
            ? fill(S.feels, {t: `${temp(c.feels)}°`}) : '',
        condition: src.condition || '',
        icon: src.icon || c.icon || 'clouds',
        wind: src.wind && src.wind !== DASH ? `${src.wind} ${u.wind ?? 'km/h'}` : '',
        windDeg: useCurrent ? (c.windDeg ?? null) : null,
        precip: useCurrent && wetNow(c.precip) ? `${c.precip} ${u.precip ?? 'mm'}/h` : '',
        hi: first ? temp(first.hi) : temp(c.hi),
        lo: first ? temp(first.lo) : temp(c.lo),
        hours: upcoming.map((h, i) => ({
            time: h.time, label: i === 0 ? (S.now ?? 'Now') : h.label, temp: h.temp,
            precip: h.precip ?? 0, snow: h.snow ?? 0, icon: h.icon,
        })),
        days: days.slice(0, 7).map(d => ({
            label: d.date === today ? (S.today ?? 'Today') : d.dayShort,
            icon: d.icon, hi: temp(d.hi), lo: temp(d.lo), hiRaw: d.hi, loRaw: d.lo,
            precip: precipLabel(d.precip, d.snow, snap.lang), snowy: !!(d.snow && d.snow >= 0.05),
        })),
        provider: (snap.provider || '').replace(/\.com$/, ''),
        updated: fill(S.updated, {time: hhmm(fetched)}),
        stale: ageSec > STALE_AFTER,
        staleText: fill(S.stale, {age: age(ageSec, S)}),
        iconDir: snap.iconDir || '/usr/share/linux-weather-near-you/icons/weather',
        strings: S,
    };
}

/** Where a card of size w×h goes: the saved spot kept inside the work area, else top-left. */
export function place(saved, w, h, area, margin = 48) {
    const fits = saved && saved.x >= 0 && saved.y >= 0;
    let x = fits ? saved.x : area.x + margin;
    let y = fits ? saved.y : area.y + margin;
    x = Math.min(Math.max(x, area.x), area.x + area.width - w);
    y = Math.min(Math.max(y, area.y), area.y + area.height - h);
    return {x: Math.round(x), y: Math.round(y)};
}

/**
 * The 24-hour chart of the large card in a w×h box: temperature points, precipitation bars and
 * labels. `hours` are present().hours (raw temperatures, mm, cm). Pure numbers, drawn by card.js.
 */
export function chart(hours, w, h, {top = 18, bottom = 22, side = 8} = {}) {
    const hs = hours.slice(0, 25).filter(x => x.temp !== null && x.temp !== undefined);
    if (hs.length < 2)
        return null;
    const temps = hs.map(x => x.temp);
    let lo = Math.min(...temps), hi = Math.max(...temps);
    if (hi - lo < 4) {                  // a flat day must not look like a storm of ups and downs
        const mid = (hi + lo) / 2;
        lo = mid - 2;
        hi = mid + 2;
    }
    const base = h - bottom;
    const x = i => side + i * (w - 2 * side) / (hs.length - 1);
    const y = t => top + (hi - t) / (hi - lo) * (base - top);
    const points = hs.map((p, i) => ({x: x(i), y: y(p.temp)}));
    const maxMm = Math.max(2, ...hs.map(p => p.precip ?? 0));
    const barW = Math.max(3, (w - 2 * side) / hs.length * 0.55);
    const bars = hs.flatMap((p, i) => {
        const mm = p.precip ?? 0;
        if (mm < 0.05)
            return [];
        const bh = Math.max(2, mm / maxMm * (base - top) * 0.45);
        return [{x: x(i) - barW / 2, y: base - bh, w: barW, h: bh, snow: (p.snow ?? 0) >= 0.05}];
    });
    // value labels: first, last and the warmest or coldest hour between them (not too close)
    const iMax = temps.indexOf(Math.max(...temps)), iMin = temps.indexOf(Math.min(...temps));
    const last = hs.length - 1;
    const mid = [iMax, iMin].find(i => i > 3 && i < last - 3);
    const valueAt = i => ({x: points[i].x, y: points[i].y - 6, text: `${temp(temps[i])}°`,
        align: i === 0 ? 'start' : i === last ? 'end' : 'middle'});
    const values = [valueAt(0), ...(mid !== undefined ? [valueAt(mid)] : []), valueAt(last)];
    const hoursText = [0, 6, 12, 18, 24].filter(i => i <= last).map(i => ({
        x: i === 0 ? 2 : i === last ? w - 2 : x(i), y: h - 6, text: hs[i].label,
        align: i === 0 ? 'start' : i === last ? 'end' : 'middle',
    }));
    return {points, bars, values, hours: hoursText, base};
}

/** Where each day's low–high bar starts and ends (0…1) on one scale for all the days shown. */
export function dayBars(days) {
    const los = days.map(d => d.loRaw).filter(v => v !== null && v !== undefined);
    const his = days.map(d => d.hiRaw).filter(v => v !== null && v !== undefined);
    if (!los.length || !his.length)
        return days.map(() => null);
    const lo = Math.min(...los), hi = Math.max(...his);
    const span = Math.max(1, hi - lo);
    return days.map(d => (d.loRaw === null || d.loRaw === undefined || d.hiRaw === null || d.hiRaw === undefined)
        ? null : {a: (d.loRaw - lo) / span, b: (d.hiRaw - lo) / span});
}

/** The work area holding point p (the card's saved corner), else the primary one. */
export function areaFor(p, areas, primary = 0) {
    if (p && p.x >= 0 && p.y >= 0) {
        const hit = areas.find(a => p.x >= a.x && p.x < a.x + a.width && p.y >= a.y && p.y < a.y + a.height);
        if (hit)
            return hit;
    }
    return areas[primary] ?? areas[0];
}
