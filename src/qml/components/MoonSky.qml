import QtQuick
import QtQuick.Shapes

// The Moon tile's visual (see weathernear/present.py: present_moon): on the right an arc of the
// sky from moonrise to moonset with the Moon where it is now (dimmed while it is below the horizon:
// at the end of the arc once today's pass is over, at the start before it); along the bottom today + 7 days as small phase images.
// The phase images are pre-rendered from NASA's LRO maps (tools/gen_moon.py), so the Moon looks
// like a photograph and only the file name changes with the phase.
Item {
    id: ms
    objectName: "moonSky"
    property var moon: ({})
    property real arcTop: -80                     // the arc may reach up beside the value and note
    readonly property var strip: moon.strip || []
    readonly property bool mirror: moon.mirror === true

    property real arcShare: 0.48                  // part of the width the arc takes (1 = all of it)
    property bool showStrip: true
    property real bigMax: 46                      // largest size of the Moon on the arc

    function src(i) {
        return System.root + "icons/moon/moon-" + (i < 10 ? "0" : "") + i + ".png"
    }

    // ---- arc (right half)
    Item {
        id: arc
        anchors { right: parent.right; rightMargin: 6 }
        y: ms.arcTop
        width: parent.width * ms.arcShare
        height: (ms.showStrip ? stripRow.y : parent.height) - 20 - y
        readonly property real x0: 18
        readonly property real x1: width - 18
        readonly property real yb: height - 4
        readonly property real ht: Math.max(20, Math.min(height - 30, 90))
        // below the horizon: at the setting end once today's pass is over, else waiting at the rise
        readonly property real p: ms.moon.progress >= 0 ? ms.moon.progress : ms.moon.gone === true ? 0.97 : 0.03
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: Theme.hair; strokeWidth: 2; fillColor: "transparent"
                strokeStyle: ShapePath.DashLine; dashPattern: [2, 3]
                startX: arc.x0; startY: arc.yb
                PathQuad { x: arc.x1; y: arc.yb; controlX: (arc.x0 + arc.x1) / 2; controlY: arc.yb - 2 * arc.ht }
            }
            ShapePath {
                strokeColor: Theme.hair; strokeWidth: 1; fillColor: "transparent"
                startX: 4; startY: arc.yb
                PathLine { x: arc.width - 4; y: arc.yb }
            }
        }
        Image {
            id: big
            objectName: "moonOnArc"
            readonly property real d: Math.max(30, Math.min(ms.bigMax, arc.height * 0.42))
            width: d; height: d
            // a quadratic Bézier with the control point in the middle: x is linear in t,
            // y = baseline − 4·h·t·(1 − t) (peak = h)
            x: arc.x0 + (arc.x1 - arc.x0) * arc.p - d / 2
            y: arc.yb - 4 * arc.ht * arc.p * (1 - arc.p) - d / 2
               - (Theme.animate ? 0.8 * (1 + Math.sin(Theme.t / 5.2 * 2 * Math.PI)) : 0)
            source: ms.moon.frame !== undefined ? ms.src(ms.moon.frame) : ""
            sourceSize: Qt.size(256, 256)
            mirror: ms.mirror
            smooth: true; mipmap: true
            opacity: ms.moon.up ? 1 : 0.45
        }
        Text {
            anchors { left: parent.left; top: parent.bottom; topMargin: 2 }
            text: "↑ " + (ms.moon.rise || "—"); color: Theme.fg2
            font.family: Theme.uiFont; font.pixelSize: 12; font.features: { "tnum": 1 }
        }
        Text {
            anchors { horizontalCenter: parent.horizontalCenter; top: parent.bottom; topMargin: 2 }
            text: ms.moon.where || ""; color: Theme.fg3
            font.family: Theme.uiFont; font.pixelSize: 11
            visible: arc.width > 230
        }
        Text {
            anchors { right: parent.right; top: parent.bottom; topMargin: 2 }
            text: "↓ " + (ms.moon.set || "—"); color: Theme.fg2
            font.family: Theme.uiFont; font.pixelSize: 12; font.features: { "tnum": 1 }
        }
    }

    // ---- today + 7 days
    Row {
        id: stripRow
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 42
        visible: ms.showStrip
        readonly property real cell: width / Math.max(1, ms.strip.length)
        Repeater {
            model: ms.strip
            delegate: Column {
                required property var modelData
                required property int index
                width: stripRow.cell
                spacing: 2
                Image {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: 24; height: 24
                    source: ms.src(parent.modelData.frame)
                    sourceSize: Qt.size(48, 48)
                    mirror: ms.mirror
                    smooth: true; mipmap: true
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: parent.modelData.label
                    color: parent.index === 0 ? Theme.accent : Theme.fg3
                    font.family: Theme.uiFont; font.pixelSize: 11
                    font.weight: parent.index === 0 ? Font.DemiBold : Font.Normal
                }
            }
        }
    }
}
