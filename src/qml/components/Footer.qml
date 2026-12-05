import QtQuick
import QtQuick.Layouts

// Source line: every value on screen comes from here (provider, licence, model, fetch time, grid point).
Rectangle {
    id: f
    property var window
    height: 32
    color: Theme.bar
    bottomLeftRadius: window && window.rounded ? Theme.windowRadius : 0
    bottomRightRadius: bottomLeftRadius
    Rectangle { anchors { left: parent.left; right: parent.right; top: parent.top } height: 1; color: Theme.glassLine }
    readonly property var meta: App.view.meta || ({})

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 18
        anchors.rightMargin: 18
        spacing: 14
        Text {
            textFormat: Text.StyledText
            linkColor: Theme.fg2
            text: (App.lang, App.t("foot.data")) + " <a href=\"https://open-meteo.com/\">Open-Meteo.com</a> (CC BY 4.0)"
                  + (f.meta.model ? " · " + f.meta.model : "") + (f.meta.fetchedLine ? " · " + f.meta.fetchedLine : "")
            color: Theme.fg3
            font.family: Theme.uiFont; font.pixelSize: 12
            elide: Text.ElideRight
            Layout.fillWidth: true
            onLinkActivated: (link) => Qt.openUrlExternally(link)
            HoverHandler { cursorShape: parent.hoveredLink ? Qt.PointingHandCursor : Qt.ArrowCursor }
        }
        Text {
            text: f.meta.grid || ""
            color: Theme.fg3
            font.family: Theme.uiFont; font.pixelSize: 12
            visible: f.width > 1000
        }
        Text {
            text: f.meta.timezone || ""
            color: Theme.fg3
            font.family: Theme.uiFont; font.pixelSize: 12
        }
    }
}
