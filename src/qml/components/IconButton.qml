import QtQuick
import QtQuick.Controls

// Flat round-cornered icon button with a tooltip.
AbstractButton {
    id: b
    property string glyph: ""
    property string tip: ""
    property color iconColor: Theme.fg2
    property color hoverColor: Theme.glass
    property int size: 32
    property real iconSize: 18
    implicitWidth: size
    implicitHeight: size
    hoverEnabled: true
    focusPolicy: Qt.TabFocus
    Accessible.name: tip
    ToolTip.visible: hovered && tip.length > 0
    ToolTip.text: tip
    ToolTip.delay: 600
    background: Rectangle {
        radius: 9
        color: b.down ? Theme.glassStrong : b.hovered ? b.hoverColor : "transparent"
        Behavior on color { ColorAnimation { duration: 120 } }
    }
    contentItem: Item {
        UiIcon {
            anchors.centerIn: parent
            name: b.glyph
            width: b.iconSize; height: b.iconSize
            color: b.iconColor
        }
    }
}
