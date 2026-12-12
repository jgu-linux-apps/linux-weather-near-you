import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

// 48 hours: the full meteogram (default) or the same numbers as a table.
GlassCard {
    id: v
    property string mode: "chart"
    function tr(k) { return App.lang, App.t(k) }
    readonly property var cols: [
        ["", 70], ["", 40], ["", 200], [(App.view.units || {}).temp || "°C", 64], ["w.feels", 104], [App.precipMode === "snow" ? "pk.snow" : "w.precip", 84], ["%", 56],
        ["w.wind", 150], ["w.clouds", 104], ["w.humidity", 0]
    ]

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 4
        RowLayout {
            Layout.fillWidth: true
            Caption { text: v.tr("h48.title"); Layout.fillWidth: true }
            Rectangle {
                radius: 10; color: Theme.glass; border.color: Theme.glassLine
                implicitWidth: modeRow.implicitWidth + 6; implicitHeight: 30
                Row {
                    id: modeRow
                    anchors.centerIn: parent
                    spacing: 2
                    Repeater {
                        model: [["chart", "h48.chart"], ["table", "h48.table"]]
                        delegate: AbstractButton {
                            id: mb
                            required property var modelData
                            readonly property bool on: v.mode === modelData[0]
                            implicitWidth: mbText.implicitWidth + 24; implicitHeight: 24
                            onClicked: v.mode = modelData[0]
                            background: Rectangle { radius: 7; color: mb.on ? Theme.glassStrong : "transparent"
                                                    border.color: mb.on ? Theme.fieldLine : "transparent" }
                            contentItem: Text {
                                id: mbText; text: v.tr(mb.modelData[1])
                                color: mb.on ? Theme.fg : Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 12
                                font.weight: mb.on ? Font.DemiBold : Font.Normal
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }
                }
            }
        }
        Meteogram {
            visible: v.mode === "chart"
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.topMargin: 6
            hours: App.view.hours || []
        }
        RowLayout {
            visible: v.mode === "table"
            spacing: 0
            Layout.leftMargin: 10
            Repeater {
                model: v.cols
                delegate: Caption {
                    required property var modelData
                    text: modelData[0].startsWith("w.") || modelData[0].startsWith("pk.") ? v.tr(modelData[0]) : modelData[0]
                    Layout.preferredWidth: modelData[1] || -1
                    Layout.fillWidth: modelData[1] === 0
                }
            }
        }
        ListView {
            id: list
            visible: v.mode === "table"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: App.view.hours || []
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            delegate: Column {
                id: wrap
                required property var modelData
                required property int index
                width: list.width
                Text {
                    visible: wrap.index === 0 || wrap.modelData.dayStart
                    text: wrap.modelData.dayName
                    color: Theme.accent
                    font.family: Theme.uiFont; font.pixelSize: 12; font.weight: Font.DemiBold
                    topPadding: wrap.index === 0 ? 2 : 12; bottomPadding: 4; leftPadding: 10
                }
                HourRow { modelData: wrap.modelData; index: wrap.index; width: wrap.width }
            }
        }
    }

    component Cell: Text {
        color: Theme.fg; font.family: Theme.uiFont; font.pixelSize: 14
        verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight
        Layout.fillHeight: true
    }

    component HourRow: Rectangle {
                id: row
                property var modelData
                property int index
                height: 40
                radius: 10
                color: index === 0 ? Theme.glassStrong : (index % 2 ? "transparent" : Qt.rgba(Theme.glass.r, Theme.glass.g, Theme.glass.b, Theme.glass.a * 0.6))
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    spacing: 0
                    Cell { text: row.modelData.hour; font.weight: Font.DemiBold; color: row.index === 0 ? Theme.accent : Theme.fg; Layout.preferredWidth: 70 }
                    Item { Layout.preferredWidth: 40; Layout.fillHeight: true
                           WeatherIcon { name: row.modelData.icon; size: 28; anchors.verticalCenter: parent.verticalCenter } }
                    Cell { text: row.modelData.condition; color: Theme.fg2; Layout.preferredWidth: 200 }
                    Cell { text: row.modelData.temp + "°"; font.family: Theme.displayFont; font.pixelSize: 16; color: Theme.temp; Layout.preferredWidth: 64 }
                    Cell { text: row.modelData.feels + "°"; color: Theme.feels; Layout.preferredWidth: 104 }
                    Cell { readonly property bool sn: App.precipMode === "snow"
                           text: sn ? row.modelData.snow + " cm" : row.modelData.precip + " mm"
                           color: (sn ? row.modelData.snowRaw : row.modelData.precipRaw) > 0 ? (sn ? Theme.snow : Theme.rain) : Theme.fg3
                           Layout.preferredWidth: 84 }
                    Cell { text: row.modelData.chance + "%"; color: row.modelData.chanceRaw >= 30 ? Theme.rain : Theme.fg3; Layout.preferredWidth: 56 }
                    RowLayout {
                        Layout.preferredWidth: 150
                        spacing: 4
                        UiIcon { name: "arrow"; width: 12; height: 12; color: Theme.wind; rotation: row.modelData.windDeg + 180 }
                        Cell { text: row.modelData.wind + " " + ((App.view.units || {}).wind || "km/h") + " · " + App.tf("w.gusts", row.modelData.gusts).toLowerCase(); color: Theme.wind; font.pixelSize: 13 }
                    }
                    Cell { text: row.modelData.clouds + "%"; color: Theme.cloud; Layout.preferredWidth: 104 }
                    Cell { text: row.modelData.humidity + "% · " + row.modelData.pressure + " hPa"; color: Theme.fg2; Layout.fillWidth: true }
                }
    }
}
