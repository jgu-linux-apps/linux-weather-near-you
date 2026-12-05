import QtQuick
import QtQuick.Shapes

// Today's sun path: sunrise → sunset arc with the sun where it is now (hidden at night).
Item {
    id: a
    property real progress: -1             // 0…1 between sunrise and sunset, -1 = night/unknown
    property string sunrise: "—"
    property string sunset: "—"
    implicitHeight: 74
    readonly property real cx: width / 2
    readonly property real rx: width / 2 - 34
    readonly property real ry: height - 26
    readonly property real base: height - 18

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {      // whole arc, dashed
            strokeColor: Theme.fg3; strokeWidth: 1.4; fillColor: "transparent"
            strokeStyle: ShapePath.DashLine; dashPattern: [2, 4]
            PathAngleArc { centerX: a.cx; centerY: a.base; radiusX: a.rx; radiusY: a.ry; startAngle: 180; sweepAngle: 180 }
        }
        ShapePath {      // travelled part
            strokeColor: "#f59e0b"; strokeWidth: 2.4; fillColor: "transparent"; capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: a.cx; centerY: a.base; radiusX: a.rx; radiusY: a.ry; startAngle: 180
                           sweepAngle: Math.max(0.01, a.progress) * 180 }
        }
    }
    Rectangle { x: a.cx - a.rx - 6; width: 2 * a.rx + 12; y: a.base; height: 1; color: Theme.hair }
    Rectangle {
        visible: a.progress >= 0
        readonly property real ang: Math.PI * (1 - a.progress)
        width: 14; height: 14; radius: 7
        x: a.cx + Math.cos(ang) * a.rx - 7; y: a.base - Math.sin(ang) * a.ry - 7
        gradient: Gradient { GradientStop { position: 0; color: "#fde68a" } GradientStop { position: 1; color: "#fb923c" } }
        border.color: Qt.rgba(1, 0.8, 0.4, 0.5); border.width: 3
    }
    Text { x: 0; y: a.base - 7; text: a.sunrise; color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 12 }
    Text { x: a.width - width; y: a.base - 7; text: a.sunset; color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 12 }
}
