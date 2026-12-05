import QtQuick
import QtQuick.Shapes
import "charts.js" as C

// Next-24-hours trend inside a tile: a line (with soft fill) or bars. Gaps stay gaps.
Item {
    id: s
    property var values: []
    property color tint: Theme.accent
    property bool bars: false
    property real minValue: NaN            // fixed scale (e.g. 0–100 %) instead of data range
    property real maxValue: NaN
    property real minSpan: 1
    readonly property var r: isNaN(minValue) ? C.range([values], 0.08, minSpan) : ({ min: minValue, max: maxValue })
    readonly property real step: width / Math.max(1, values.length)
    function xOf(i) { return (i + 0.5) * step }
    function yOf(v) { return 2 + (1 - (v - r.min) / Math.max(1e-6, r.max - r.min)) * (height - 4) }

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: "transparent"
            fillGradient: LinearGradient {
                x1: 0; y1: 0; x2: 0; y2: s.height
                GradientStop { position: 0; color: Qt.rgba(s.tint.r, s.tint.g, s.tint.b, s.bars ? 0.85 : 0.22) }
                GradientStop { position: 1; color: Qt.rgba(s.tint.r, s.tint.g, s.tint.b, s.bars ? 0.55 : 0) }
            }
            PathSvg { path: s.bars ? C.bars(s.values, s.xOf, s.yOf, s.height, Math.max(1.5, s.step * 0.6))
                                   : C.area(s.values, s.xOf, s.yOf, s.height) }
        }
        ShapePath {
            strokeColor: s.bars ? "transparent" : s.tint
            strokeWidth: 2; fillColor: "transparent"; capStyle: ShapePath.RoundCap
            PathSvg { path: s.bars ? "" : C.line(s.values, s.xOf, s.yOf) }
        }
    }
    Rectangle { visible: s.bars; anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.hair }
}
