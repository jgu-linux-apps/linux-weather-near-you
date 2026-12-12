.pragma library
// Chart geometry for the Aurora charts (QtQuick.Shapes PathSvg strings).
// Missing values (null/undefined/NaN) break the line into segments: a gap, never a made-up value.

function isNum(v) { return v !== null && v !== undefined && typeof v === "number" && isFinite(v) }

// min/max over several arrays, ignoring gaps; padded so lines don't touch the edges
function range(arrays, pad, minSpan) {
    let lo = Infinity, hi = -Infinity
    for (const a of arrays) for (const v of a) if (isNum(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v) }
    if (lo === Infinity) return { min: 0, max: 1, empty: true }
    const span = Math.max(hi - lo, minSpan || 1)
    const mid = (hi + lo) / 2
    return { min: mid - span / 2 - span * (pad || 0), max: mid + span / 2 + span * (pad || 0), empty: false }
}

// "nice" tick values between min and max (1, 2, 5 × 10^n steps)
function ticks(min, max, count) {
    const raw = (max - min) / Math.max(1, count)
    const mag = Math.pow(10, Math.floor(Math.log10(raw)))
    const step = [1, 2, 5, 10].map(m => m * mag).find(s => s >= raw * 0.75) || raw
    const out = []
    for (let v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) out.push(Math.round(v * 1000) / 1000)
    return out
}

function segments(values, xOf, yOf) {
    const segs = []
    let cur = []
    for (let i = 0; i < values.length; i++) {
        if (!isNum(values[i])) { if (cur.length) segs.push(cur); cur = []; continue }
        cur.push([xOf(i), yOf(values[i])])
    }
    if (cur.length) segs.push(cur)
    return segs
}

function f(n) { return n.toFixed(1) }

// monotone cubic (Fritsch–Carlson): smooth, but never above/below the real values between points
function curve(p) {
    if (p.length === 1) return `M${f(p[0][0])} ${f(p[0][1])} h0.1 `
    if (p.length === 2) return `M${f(p[0][0])} ${f(p[0][1])} L${f(p[1][0])} ${f(p[1][1])} `
    const n = p.length, dx = [], dy = [], m = [], t = []
    for (let i = 0; i < n - 1; i++) { dx.push(p[i + 1][0] - p[i][0]); dy.push(p[i + 1][1] - p[i][1]); m.push(dy[i] / dx[i]) }
    t.push(m[0])
    for (let i = 1; i < n - 1; i++) t.push(m[i - 1] * m[i] <= 0 ? 0 : (m[i - 1] + m[i]) / 2)
    t.push(m[n - 2])
    for (let i = 0; i < n - 1; i++) {
        if (m[i] === 0) { t[i] = 0; t[i + 1] = 0; continue }
        const a = t[i] / m[i], b = t[i + 1] / m[i], h = a * a + b * b
        if (h > 9) { const s = 3 / Math.sqrt(h); t[i] = s * a * m[i]; t[i + 1] = s * b * m[i] }
    }
    let d = `M${f(p[0][0])} ${f(p[0][1])} `
    for (let i = 0; i < n - 1; i++) {
        const c = dx[i] / 3
        d += `C${f(p[i][0] + c)} ${f(p[i][1] + c * t[i])} ${f(p[i + 1][0] - c)} ${f(p[i + 1][1] - c * t[i + 1])} ${f(p[i + 1][0])} ${f(p[i + 1][1])} `
    }
    return d
}

function line(values, xOf, yOf) {
    return segments(values, xOf, yOf).map(curve).join("")
}

// filled area under the line down to `base` (y in pixels), one closed shape per segment
function area(values, xOf, yOf, base) {
    return segments(values, xOf, yOf).map(s =>
        s.length < 2 ? "" : curve(s) + `L${f(s[s.length - 1][0])} ${f(base)} L${f(s[0][0])} ${f(base)} Z `).join("")
}

// band between two series (wind speed → gusts)
function band(lowVals, highVals, xOf, yOf) {
    const both = lowVals.map((v, i) => isNum(v) && isNum(highVals[i]) ? i : -1)
    let d = "", run = []
    const flush = () => {
        if (run.length > 1) {
            const top = run.map(i => [xOf(i), yOf(highVals[i])])
            const bot = run.slice().reverse().map(i => [xOf(i), yOf(lowVals[i])])
            d += curve(top) + "L" + bot.map(q => `${f(q[0])} ${f(q[1])}`).join(" L") + " Z "
        }
        run = []
    }
    for (const i of both) { if (i < 0) flush(); else run.push(i) }
    flush()
    return d
}

// bars (precipitation): one rect per value > 0, rounded top omitted for speed
// minX: nothing is drawn left of it (the lines start at the first point, so does the first bar)
function bars(values, xOf, yOf, base, width, minX) {
    let d = ""
    for (let i = 0; i < values.length; i++) {
        const v = values[i]
        if (!isNum(v) || v <= 0) continue
        const x1 = xOf(i) + width / 2, y = Math.min(yOf(v), base - 1.5)
        const x = isNum(minX) ? Math.max(minX, xOf(i) - width / 2) : xOf(i) - width / 2
        if (x1 - x < 0.5) continue
        d += `M${f(x)} ${f(base)} L${f(x)} ${f(y)} L${f(x1)} ${f(y)} L${f(x1)} ${f(base)} Z `
    }
    return d
}

function count(values) { let c = 0; for (const v of values) if (isNum(v)) c++; return c }
