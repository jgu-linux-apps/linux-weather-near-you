import QtQuick
import QtQuick.Controls

// Text button: `primary` uses the Aurora gradient, otherwise a glass pill.
AbstractButton {
    id: b
    property bool primary: false
    implicitHeight: 34
    implicitWidth: label.implicitWidth + 28
    hoverEnabled: true
    background: Rectangle {
        radius: 10
        opacity: b.enabled ? 1 : 0.5
        color: b.primary ? "transparent" : (b.hovered ? Theme.glassStrong : Theme.glass)
        border.color: b.primary ? "transparent" : Theme.glassLine
        gradient: b.primary ? grad : null
        Gradient {
            id: grad
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Theme.gradA }
            GradientStop { position: 1; color: Theme.gradB }
        }
    }
    contentItem: Text {
        id: label
        text: b.text
        color: b.primary ? "white" : Theme.fg
        font.family: Theme.uiFont
        font.pixelSize: 13
        font.weight: Font.Medium
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
}
