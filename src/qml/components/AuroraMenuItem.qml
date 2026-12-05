import QtQuick
import QtQuick.Controls

// One row of AuroraMenu: line icon, label, and a small switch when the item is checkable.
MenuItem {
    id: it
    property string glyph: ""
    property bool danger: false          // e.g. Quit: red-tinted icon and hover
    implicitHeight: 42
    implicitWidth: row.implicitWidth + leftPadding + rightPadding
    leftPadding: 10
    rightPadding: 12
    hoverEnabled: true
    topInset: 2                          // highlights of neighbouring rows never touch
    bottomInset: 2

    indicator: null
    arrow: null

    background: Rectangle {
        radius: 10
        opacity: it.highlighted || it.down ? 1 : 0
        color: it.danger ? Qt.rgba(0.94, 0.27, 0.27, Theme.dark ? 0.16 : 0.10) : "transparent"
        gradient: it.danger ? null : hl
        Gradient {
            id: hl
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.rgba(0.49, 0.36, 1, Theme.dark ? 0.26 : 0.14) }
            GradientStop { position: 1; color: Qt.rgba(0.13, 0.72, 0.90, Theme.dark ? 0.18 : 0.10) }
        }
        Behavior on opacity { NumberAnimation { duration: 90 } }
    }

    contentItem: Item {
        implicitWidth: row.implicitWidth + (it.checkable ? 48 : 0)
        implicitHeight: 24
        Row {
            id: row
            anchors.verticalCenter: parent.verticalCenter
            spacing: 12
            Rectangle {                 // icon tile
                width: 28; height: 28; radius: 8
                anchors.verticalCenter: parent.verticalCenter
                color: it.danger ? Qt.rgba(0.94, 0.27, 0.27, Theme.dark ? 0.16 : 0.10)
                                 : (Theme.dark ? Qt.rgba(1, 1, 1, 0.07) : Qt.rgba(0.43, 0.30, 1, 0.08))
                UiIcon {
                    anchors.centerIn: parent
                    width: 16; height: 16
                    name: it.glyph
                    lineWidth: 2
                    color: it.danger ? Theme.bad : it.highlighted ? Theme.accent : Theme.fg2
                }
            }
            Text {
                id: label
                anchors.verticalCenter: parent.verticalCenter
                text: it.text
                color: it.danger && it.highlighted ? Theme.bad : Theme.fg
                font.family: Theme.uiFont
                font.pixelSize: 14
                font.weight: Font.Medium
            }
        }
        Rectangle {                     // switch for checkable items (Full screen), at the right edge
            visible: it.checkable
            width: 34; height: 20; radius: 10
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            color: it.checked ? "transparent" : (Theme.dark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(0.12, 0.10, 0.23, 0.12))
            border.color: it.checked ? "transparent" : Theme.fieldLine
            gradient: it.checked ? sg : null
            Gradient { id: sg; orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Theme.gradA } GradientStop { position: 1; color: Theme.gradB } }
            Rectangle {
                width: 14; height: 14; radius: 7; y: 3
                x: it.checked ? parent.width - width - 3 : 3
                color: "white"
                Behavior on x { NumberAnimation { duration: 120 } }
            }
        }
    }
}
