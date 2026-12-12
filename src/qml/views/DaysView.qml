import QtQuick
import QtQuick.Layouts
import "../components"

// 14 days: list with temperature ranges + details of the selected day.
RowLayout {
    id: v
    spacing: 14
    property int sel: 0
    readonly property var days: App.view.days || []
    readonly property var units: App.view.units || ({ temp: "°C", wind: "km/h" })
    readonly property var d: days.length ? days[Math.min(sel, days.length - 1)] : ({})
    readonly property real lo: Math.min.apply(null, days.map(x => x.loRaw === null ? 99 : x.loRaw).concat([99]))
    readonly property real hi: Math.max.apply(null, days.map(x => x.hiRaw === null ? -99 : x.hiRaw).concat([-99]))
    readonly property bool snowMode: App.precipMode === "snow"     // the rain/snow switch
    function tr(k) { return App.lang, App.t(k) }

    GlassCard {
        Layout.fillWidth: true
        Layout.fillHeight: true
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 8
            spacing: 0
            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 6; Layout.rightMargin: 4; Layout.bottomMargin: 4
                Caption { text: v.tr("nav.d14"); Layout.fillWidth: true }
                PrecipSwitch {}
            }
            Repeater {
                model: v.days
                delegate: AbstractButtonRow {}
            }
        }
    }

    component Cell: Rectangle {
        id: cell
        property string caption
        property string value
        property string note
        Layout.fillWidth: true
        // tall enough for caption + value + note (a fixed 64 px cut the note off at the bottom edge)
        implicitHeight: Math.max(84, cellCol.implicitHeight + 26)
        radius: 14
        color: Theme.glassStrong
        ColumnLayout {
            id: cellCol
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 13 }
            spacing: 3
            Caption { text: cell.caption }
            Text { text: cell.value; color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 22 }
            Text { text: cell.note; color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 12
                   elide: Text.ElideRight; Layout.fillWidth: true }
        }
    }

    component AbstractButtonRow: Rectangle {
        id: row
        required property var modelData
        required property int index
        Layout.fillWidth: true
        Layout.fillHeight: true
        radius: 12
        color: v.sel === index ? Theme.glassStrong : hover.hovered ? Qt.rgba(Theme.glass.r, Theme.glass.g, Theme.glass.b, Theme.glass.a * 0.7) : "transparent"
        border.color: v.sel === index ? (Theme.dark ? Qt.rgba(0.13, 0.83, 0.93, 0.35) : Theme.glassLine) : "transparent"
        HoverHandler { id: hover }
        TapHandler { onTapped: v.sel = row.index }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            spacing: 12
            ColumnLayout {
                spacing: 0
                Layout.preferredWidth: 84
                Text { text: row.modelData.label; color: Theme.fg; font.family: Theme.uiFont; font.pixelSize: 14; font.weight: Font.DemiBold }
                Text { text: row.modelData.date; color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 12 }
            }
            Item { Layout.preferredWidth: 34; Layout.preferredHeight: 30
                   WeatherIcon { anchors.centerIn: parent; name: row.modelData.icon; size: 30; opacity: row.modelData.lowConfidence ? 0.6 : 1 } }
            Text { text: row.modelData.condition; color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 14
                   elide: Text.ElideRight; Layout.preferredWidth: 190; Layout.maximumWidth: 190 }
            Text { text: row.modelData.lo + "°"; color: Theme.fg3; font.family: Theme.displayFont; font.pixelSize: 14
                   horizontalAlignment: Text.AlignRight; Layout.preferredWidth: 34 }
            Rectangle {
                Layout.fillWidth: true; Layout.minimumWidth: 120; height: 6; radius: 3; color: Theme.hair
                Rectangle {
                    readonly property real span: Math.max(1, v.hi - v.lo)
                    x: (row.modelData.loRaw - v.lo) / span * parent.width
                    width: Math.max(6, (row.modelData.hiRaw - row.modelData.loRaw) / span * parent.width)
                    height: parent.height; radius: 3
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "#60a5fa" } GradientStop { position: 0.5; color: "#facc15" }
                        GradientStop { position: 1; color: "#fb923c" } }
                }
            }
            Text { text: row.modelData.hi + "°"; color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 14; Layout.preferredWidth: 34 }
            ColumnLayout {
                spacing: 0
                Layout.preferredWidth: 70
                Text { text: v.snowMode ? (row.modelData.snowRaw >= 0.1 ? row.modelData.snow + " cm" : "—")
                                        : (row.modelData.precipRaw > 0 ? row.modelData.precip + " mm" : "—")
                       color: v.snowMode ? Theme.snow : Theme.rain
                       font.family: Theme.uiFont; font.pixelSize: 13; font.weight: Font.DemiBold }
                Text { text: row.modelData.chance + "%"; color: v.snowMode ? Theme.snow : Theme.rain; opacity: 0.75; font.family: Theme.uiFont; font.pixelSize: 11 }
            }
            RowLayout {
                Layout.preferredWidth: 80
                spacing: 4
                UiIcon { name: "arrow"; width: 11; height: 11; color: Theme.wind; rotation: row.modelData.windDeg + 180 }
                Text { text: row.modelData.wind + " " + v.units.wind; color: Theme.wind; font.family: Theme.uiFont; font.pixelSize: 13 }
            }
        }
    }

    GlassCard {
        Layout.preferredWidth: Math.max(400, v.width * 0.36)
        Layout.fillHeight: true
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 18
            spacing: 10
            Caption { text: (v.d.label || "") + " · " + (v.d.dayLong || "") + ", " + (v.d.date || "") }
            RowLayout {
                spacing: 12
                WeatherIcon { name: v.d.icon || ""; size: 64; animated: true }
                ColumnLayout {
                    spacing: 2
                    Layout.fillWidth: true
                    Text { text: v.d.condition || ""; color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 22
                           font.weight: Font.Medium; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                    Text { text: "↑ " + (v.d.hi || "—") + "°   ↓ " + (v.d.lo || "—") + "°"
                           color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 18 }
                }
            }
            GridLayout {
                columns: 2
                rowSpacing: 8
                columnSpacing: 8
                Layout.fillWidth: true
                Cell { caption: v.tr("w.feels"); value: v.d.hasFeels ? "↑ " + v.d.feelsHi + "° ↓ " + v.d.feelsLo + "°" : "—"
                       note: v.d.hasFeels ? "" : v.tr("d.feelsNone") }
                Cell { caption: v.tr(v.snowMode ? "pk.snow" : "w.precip")
                       value: v.snowMode ? (v.d.snow || "—") + " cm" : (v.d.precip || "—") + " mm"
                       note: v.snowMode ? v.tr("w.precip") + " " + (v.d.precip || "—") + " mm · " + App.tf("w.precip.chance", v.d.chance || "—")
                                        : App.tf("w.precip.chance", v.d.chance || "—") + " · " + (v.d.precipHours || "—") + " h" }
                Cell { caption: v.tr("w.wind"); value: (v.d.wind || "—") + " " + v.units.wind
                       note: App.tf("w.gusts", (v.d.gusts || "—") + " " + v.units.wind) + " · " + App.tf("w.from", v.d.windDir || "—") }
                Cell { caption: v.tr("w.clouds"); value: (v.d.clouds || "—") + " %"; note: v.tr("d.cloudsMean") }
                Cell { caption: v.tr("w.sun"); value: (v.d.sunrise || "—") + " – " + (v.d.sunset || "—"); note: v.d.daylight || "" }
                Cell { caption: v.tr("w.uv"); value: v.d.uv || "—"; note: "" }
            }
            Caption { text: v.tr("d.hourly"); Layout.topMargin: 4 }
            Meteogram {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 170
                hours: v.d.hours || []
                compact: true
                nowIndex: -1
            }
            Text {
                text: v.tr("d14.note")
                color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 12
                wrapMode: Text.WordWrap; Layout.fillWidth: true
            }
        }
    }
}
