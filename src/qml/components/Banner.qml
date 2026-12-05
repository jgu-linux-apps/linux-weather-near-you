import QtQuick
import QtQuick.Layouts

// One-line notice above the content: offline / rate limit / low location accuracy / location error.
Rectangle {
    id: b
    property string severity: "info"        // info | warning | error
    property string title: ""
    property string body: ""
    property string actionText: ""
    property string secondText: ""
    signal action()
    signal second()

    readonly property color tint: severity === "error" ? Theme.bad : severity === "warning" ? Theme.warn : Theme.accent
    radius: 14
    color: Qt.rgba(tint.r, tint.g, tint.b, Theme.dark ? 0.14 : 0.12)
    border.color: Qt.rgba(tint.r, tint.g, tint.b, 0.45)
    implicitHeight: row.implicitHeight + 18

    RowLayout {
        id: row
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 14; rightMargin: 10 }
        spacing: 12
        UiIcon {
            name: b.severity === "info" ? "info" : b.severity === "error" ? "offline" : "warn"
            color: b.tint; width: 18; height: 18
        }
        ColumnLayout {
            spacing: 2
            Layout.fillWidth: true
            Text {
                visible: b.title.length > 0
                text: b.title; color: Theme.fg
                font.family: Theme.uiFont; font.pixelSize: 13; font.weight: Font.DemiBold
                Layout.fillWidth: true; elide: Text.ElideRight
            }
            Text {
                visible: b.body.length > 0
                text: b.body; color: Theme.fg2
                font.family: Theme.uiFont; font.pixelSize: 13
                wrapMode: Text.WordWrap; Layout.fillWidth: true
            }
        }
        AuroraButton { visible: b.secondText.length > 0; text: b.secondText; onClicked: b.second() }
        AuroraButton { visible: b.actionText.length > 0; text: b.actionText; primary: true; onClicked: b.action() }
    }
}
