// Pure logic of the widget extension (widget-extension/lib/snapshot.js).
// Run by tests/test_widget.py: gjs -m tests/test-widget-extension.js SNAPSHOT.json
import GLib from 'gi://GLib';
import * as S from '../widget-extension/lib/snapshot.js';

let failed = 0, passed = 0;
function eq(actual, expected, name) {
    const a = JSON.stringify(actual), e = JSON.stringify(expected);
    if (a === e) passed++;
    else { failed++; print(`FAIL ${name}: got ${a}, expected ${e}`); }
}
function ok(v, name) { eq(!!v, true, name); }

const [path] = ARGV;
const [, bytes] = GLib.file_get_contents(path);
const snap = S.parse(new TextDecoder().decode(bytes));
ok(snap, 'parse snapshot');
eq(S.parse(''), null, 'empty file');
eq(S.parse('{oops'), null, 'damaged file');
eq(S.parse('{"format": 99, "hours": [], "days": [], "current": {}}'), null, 'unknown format');

eq(S.temp(-0.4), '0', 'no minus zero');
eq(S.temp(-2.6), '−3', 'real minus sign');
eq(S.temp(null), S.DASH, 'missing temp');
eq(S.amount(0.02, 'pl'), '', 'trace amount hidden');
eq(S.amount(3.45, 'pl'), '3,5', 'comma in Polish');
eq(S.amount(12.3, 'en'), '12', 'big amounts rounded');
eq(S.wetNow('0,0'), false, 'dry now');
eq(S.wetNow('< 0,1'), true, 'trace now');
eq(S.wetNow('1,4'), true, 'rain now');
eq(S.age(5 * 60, snap.strings), '5 min', 'age minutes');
eq(S.age(3 * 3600, snap.strings), '3 h', 'age hours');
eq(S.age(3 * 86400, snap.strings), '3 d', 'age days');

const f = snap.fetched;
const today = snap.days[0].date;
const fresh = S.present(snap, f + 300, today, () => '13:30');
eq(fresh.place, 'Kraków', 'place');
eq(fresh.temp, S.temp(snap.current.temp), 'fresh: the observed temperature');
ok(fresh.feels.startsWith('odczuwalna '), 'fresh: feels like');
eq(fresh.stale, false, 'fresh: not stale');
eq(fresh.updated, 'aktualizacja 13:30', 'updated text');
eq(fresh.days[0].label, 'Dziś', 'first day is today');
eq(fresh.days[1].label, snap.days[1].dayShort, 'then weekday names');
eq(fresh.hours[0].label, 'Teraz', 'first hour is now');
eq(fresh.hi, S.temp(snap.days[0].hi), 'today high');
eq(fresh.provider, 'Open-Meteo', 'provider without .com');
ok(fresh.wind.endsWith(' km/h'), 'wind with its unit');

// three hours later: the forecast hour replaces the old observation, badge with the age
const later = S.present(snap, f + 3 * 3600 + 60, today);
const h3 = snap.hours.find(h => h.time <= f + 3 * 3600 + 60 && f + 3 * 3600 + 60 < h.time + 3600);
eq(later.temp, S.temp(h3.temp), 'stale: temperature of the current hour');
eq(later.feels, '', 'stale: no feels (only observed)');
eq(later.stale, true, 'stale after 2 h');
eq(later.staleText, 'dane sprzed 3 h', 'stale text');
eq(later.hours[0].time, h3.time, 'hours start at the current hour');

// next day: yesterday is gone, the new first day is "today"
const next = S.present(snap, f + 86400, snap.days[1].date);
eq(next.days[0].label, 'Dziś', 'next day: today label moves');
eq(next.hi, S.temp(snap.days[1].hi), 'next day: its own high');

// placement inside the work area
const area = {x: 0, y: 32, width: 1920, height: 1020};
eq(S.place({x: -1, y: -1}, 300, 200, area), {x: 48, y: 80}, 'default spot top left');
eq(S.place({x: 1800, y: 900}, 300, 200, area), {x: 1620, y: 852}, 'kept inside the screen');
eq(S.place(null, 300, 200, area), {x: 48, y: 80}, 'no saved spot');

// large card: 24 h chart and day bars
const ch = S.chart(fresh.hours, 356, 96);
eq(ch.points.length, 25, 'chart: 25 hourly points (now + 24 h)');
ok(ch.points.every(p => p.y >= 18 - 0.01 && p.y <= ch.base + 0.01), 'chart: points inside the plot');
eq(ch.hours[0].text, 'Teraz', 'chart: first hour label');
eq(ch.hours.length, 5, 'chart: five hour labels');
eq(ch.values[0].align, 'start', 'chart: first value label aligned to the left');
ok(ch.bars.every(b => b.h > 0 && b.y + b.h <= ch.base + 0.01), 'chart: bars stand on the base line');
eq(S.chart([], 100, 50), null, 'chart: nothing to draw');
const flat = S.chart(Array.from({length: 25}, (_, i) => ({temp: 5, precip: 0, label: String(i)})), 100, 60);
ok(flat.points.every(p => Math.abs(p.y - flat.points[0].y) < 0.01), 'chart: a flat day is a flat line');
const rain = S.chart([{temp: 1, precip: 4, snow: 2, label: 'a'}, {temp: 2, precip: 0, label: 'b'}], 100, 60);
eq(rain.bars.length, 1, 'chart: a bar only for wet hours');
eq(rain.bars[0].snow, true, 'chart: snow bar marked');

const bars = S.dayBars(fresh.days);
ok(bars.every(b => b && b.a >= 0 && b.b <= 1 && b.a <= b.b), 'day bars on one scale');
eq(S.dayBars([{loRaw: null, hiRaw: 3}]), [null], 'day bars: missing values');

// several monitors: the saved spot keeps its own monitor
const areas = [{x: 0, y: 32, width: 1920, height: 1020}, {x: 1920, y: 0, width: 1280, height: 1024}];
eq(S.areaFor({x: 2000, y: 100}, areas, 0), areas[1], 'second monitor kept');
eq(S.areaFor({x: 4000, y: 100}, areas, 0), areas[0], 'unplugged monitor: back to the primary');
eq(S.areaFor({x: -1, y: -1}, areas, 1), areas[1], 'no saved spot: primary');

print(`${passed} passed, ${failed} failed`);
if (failed)
    imports.system.exit(1);
