import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import "../components"

// "Now": current conditions + six tiles (each with its next-24-hours trend) + coming days +
// a 24-hour meteogram. Temperature, feels like, precipitation, wind and clouds at one glance.
Item {
    id: v
    signal dayClicked(int index)
    signal openMap(string layer)
    signal openMoon()
    readonly property var cur: App.view.current || ({})
    property string heroSky: cur.sky || "clouds"      // Main passes --sky through
    property bool heroPrecip: !!cur.precipNow
    readonly property var units: App.view.units || ({ temp: "°C", wind: "km/h" })
    readonly property var hours24: (App.view.hours || []).slice(0, 24)
    readonly property var days: App.view.days || []
    readonly property var moon: App.view.moon || ({})
    function tr(k) { return App.lang, App.t(k) }
    function series(key) { return hours24.map(h => h[key]) }
    readonly property bool snowMode: App.precipMode === "snow"     // the rain/snow switch
    // top row: room for the hero card's content, the rest goes to the 24 h meteogram
    readonly property real topH: Math.max(390, Math.min(480, height * 0.52))

    component Small: Text {
        color: Theme.fg2
        font.family: Theme.uiFont
        font.pixelSize: 13
        wrapMode: Text.WordWrap
        Layout.fillWidth: true
    }
    component Tile: GlassCard {
        id: tile
        property string caption
        property string value
        property string unit
        property string note
        property string badge: "24 h"
        property bool precipSwitch: false     // the Precipitation tile carries the rain/snow switch
        property real noteRight: 0          // keeps the note clear of a visual on the right (Moon arc)
        // the whole tile reacts, not only its chart area (the Moon on its arc sits above that area)
        property bool clickable: false
        readonly property bool hovered: tileHov.hovered
        signal tapped()
        HoverHandler { id: tileHov; enabled: tile.clickable; cursorShape: Qt.PointingHandCursor }
        TapHandler { enabled: tile.clickable; onTapped: tile.tapped() }
        default property alias extra: viz.data
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 120
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 2
            RowLayout {
                Layout.fillWidth: true
                // the Precipitation tile: the switch itself is the title ("Deszcz | Śnieg"), so nothing is cut off
                PrecipSwitch { mini: true; visible: tile.precipSwitch; Layout.topMargin: -3; Layout.bottomMargin: -3 }
                Caption { text: tile.caption; Layout.fillWidth: true; visible: !tile.precipSwitch }
                Item { Layout.fillWidth: true; visible: tile.precipSwitch }
                Caption { text: tile.badge; font.letterSpacing: 0.5; opacity: 0.8; visible: tile.width > 200 && (!tile.precipSwitch || tile.width > 260) }
            }
            Row {
                spacing: 4
                Layout.topMargin: 2
                Text {
                    id: big
                    text: tile.value; color: Theme.fg
                    font.family: Theme.displayFont; font.pixelSize: 34; font.weight: Font.Light
                    font.features: { "tnum": 1 }
                }
                Text {
                    text: tile.unit; color: Theme.fg2
                    font.family: Theme.uiFont; font.pixelSize: 15
                    anchors.baseline: big.baseline
                }
            }
            Small { text: tile.note; maximumLineCount: 2; elide: Text.ElideRight; Layout.rightMargin: tile.noteRight }
            Item { id: viz; Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 24; Layout.topMargin: 4 }
        }
    }

    GridLayout {
        anchors.fill: parent
        columns: 3
        rows: 2
        columnSpacing: 14
        rowSpacing: 14

        // ---- hero: today's weather, wide, with its own living sky behind the text
        GlassCard {
            id: hero
            Layout.preferredWidth: Math.round(Math.max(470, (v.width - 330 - 28) * 0.48))
            Layout.preferredHeight: v.topH
            Layout.maximumHeight: v.topH
            Layout.fillHeight: true
            clip: true
            SkyBackground {
                anchors.fill: parent
                anchors.margins: 1
                inCard: true
                cornerRadius: Theme.radius - 1
                objectName: "heroSky"
                sky: v.heroSky
                precip: v.heroPrecip         // continuous rain/snow here, only while it falls now
            }
            // readability: a soft glass veil, denser behind the text on the left
            Rectangle {
                anchors.fill: parent
                radius: Theme.radius
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: Theme.dark ? Qt.rgba(0.05, 0.06, 0.12, 0.55) : Qt.rgba(1, 1, 1, 0.62) }
                    GradientStop { position: 0.55; color: Theme.dark ? Qt.rgba(0.05, 0.06, 0.12, 0.30) : Qt.rgba(1, 1, 1, 0.34) }
                    GradientStop { position: 1.0; color: Theme.dark ? Qt.rgba(0.05, 0.06, 0.12, 0.12) : Qt.rgba(1, 1, 1, 0.10) }
                }
            }
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 22
                spacing: 2
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Small { text: v.cur.dateLong || ""; font.pixelSize: 14; color: Theme.fg2 }
                        RowLayout {
                            spacing: 0
                            Layout.topMargin: 4
                            Text {
                                text: v.cur.temp || "—"
                                color: Theme.fg
                                font.family: Theme.displayFont; font.weight: Font.ExtraLight
                                font.pixelSize: Math.min(150, Math.max(86, hero.height * 0.34))
                                font.letterSpacing: -4
                            }
                            Text {
                                text: v.units.temp; color: Theme.fg
                                font.family: Theme.displayFont; font.pixelSize: 40; font.weight: Font.Light
                                Layout.alignment: Qt.AlignTop; Layout.topMargin: 18
                            }
                        }
                        Text {
                            text: v.cur.condition || ""
                            color: Theme.fg
                            font.family: Theme.displayFont; font.pixelSize: 26; font.weight: Font.Medium
                            Layout.fillWidth: true; wrapMode: Text.WordWrap
                        }
                        Small {
                            text: v.tr("w.feels") + " " + (v.cur.feels || "—") + "° · ↑ " + (v.cur.hi || "—") + "° ↓ " + (v.cur.lo || "—") + "°"
                            font.pixelSize: 15; color: Theme.fg
                        }
                        Small {
                            text: v.tr("w.wind") + " " + (v.cur.wind || "—") + " " + v.units.wind + " · " + v.tr("w.precip").toLowerCase()
                                  + " " + (v.cur.precip || "—") + " mm · " + v.tr("w.clouds").toLowerCase() + " " + (v.cur.clouds || "—") + "%"
                            font.pixelSize: 13
                        }
                    }
                    WeatherIcon {
                        name: v.cur.icon || ""; animated: true
                        size: Math.min(170, Math.max(96, hero.height * 0.40))
                        Layout.alignment: Qt.AlignRight | Qt.AlignTop
                    }
                }
                Item { Layout.fillHeight: true }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 16
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: nc.implicitHeight + 18
                        radius: 14
                        color: Theme.dark ? Qt.rgba(0.05, 0.06, 0.12, 0.45) : Qt.rgba(1, 1, 1, 0.72)
                        ColumnLayout {
                            id: nc
                            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 12 }
                            spacing: 5
                            Text {
                                text: v.cur.nowcast || "—"
                                color: Theme.fg; font.family: Theme.uiFont; font.pixelSize: 13; font.weight: Font.DemiBold
                                wrapMode: Text.WordWrap; Layout.fillWidth: true
                            }
                            Sparkline {
                                Layout.fillWidth: true; Layout.preferredHeight: 18
                                values: v.cur.nowcastBars || []
                                bars: true; tint: Theme.rain; minValue: 0
                                maxValue: Math.max(0.5, Math.max.apply(null, (v.cur.nowcastBars || [0]).concat([0])))
                            }
                            Text { text: v.tr("w.nowcast.src"); color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 11 }
                        }
                    }
                    SunArc {
                        Layout.preferredWidth: Math.min(260, hero.width * 0.4)
                        Layout.preferredHeight: 72
                        Layout.alignment: Qt.AlignBottom
                        progress: v.cur.sunProgress === undefined ? -1 : v.cur.sunProgress
                        sunrise: v.cur.sunrise || "—"; sunset: v.cur.sunset || "—"
                    }
                }
            }
        }

        // ---- tiles: 2 columns, two rows visible, ▲▼ to page through the rest
        Item {
            id: tilesBox
            objectName: "tilesBox"
            Layout.fillWidth: true
            Layout.preferredHeight: v.topH
            Layout.maximumHeight: v.topH
            Layout.fillHeight: true
            readonly property var tiles: [
                { key: "feels", map: "temp", caption: v.tr("w.feels"), value: v.cur.feels || "—", unit: v.units.temp,
                  note: (v.cur.feelsNote || "") + " · " + (v.cur.actual || ""), series: "feelsRaw", tint: Theme.feels, minSpan: 4 },
                v.snowMode
                ? { key: "precip", map: "precip", caption: v.tr("pk.snow"), value: v.cur.snow24 || "—", unit: "cm",
                    note: [v.cur.snowPeak || v.cur.snowNext || "", v.cur.snowDepth || ""].filter(x => x).join(" · "),
                    series: "snowRaw", tint: Theme.snow, bars: true, min: 0 }
                : { key: "precip", map: "precip", caption: v.tr("w.precip"), value: v.cur.precip || "—", unit: "mm",
                    note: App.tf("w.precip.chance", v.cur.precipChance || "—") + " · " + App.tf("w.precip.today", v.cur.precipToday || "—"),
                    series: "precipRaw", tint: Theme.rain, bars: true, min: 0 },
                { key: "wind", map: "wind", caption: v.tr("w.wind"), value: v.cur.wind || "—", unit: v.units.wind,
                  note: App.tf("w.gusts", (v.cur.gusts || "—") + " " + v.units.wind) + " · " + App.tf("w.from", v.cur.windDir || "—"),
                  series: "windRaw", tint: Theme.wind, minSpan: 5 },
                { key: "clouds", map: "clouds", caption: v.tr("w.clouds"), value: v.cur.clouds || "—", unit: "%",
                  note: App.tf("w.visibility", v.cur.visibility || "—"), series: "cloudsRaw", tint: Theme.cloud, min: 0, max: 100 },
                { key: "humidity", caption: v.tr("w.humidity"), value: v.cur.humidity || "—", unit: "%",
                  note: (v.cur.pressure || "—") + " hPa · " + App.tf("w.dew", v.cur.dew || "—"),
                  series: "humidityRaw", tint: Theme.accent, min: 0, max: 100 },
                { key: "uv", caption: v.tr("w.uv"), value: v.cur.uv || "—", unit: "",
                  note: (v.cur.uvLevel || "") + " · " + App.tf("w.uv.max", v.cur.uvMax || "—"), series: "uvRaw", tint: "#eab308", min: 0, minMax: 3 },
                // 7th tile: spans both columns of the last page, so that page has no empty slot
                { key: "moon", caption: v.tr("moon.title"), value: v.moon.pct || "—", unit: "%", badge: v.tr("moon.week"), tint: Theme.accent,
                  note: (v.moon.phase || "") + (v.moon.soon ? "\n" + v.moon.soon : ""), wide: true }
            ]
            readonly property int rows: Math.ceil(tiles.length / 2)
            readonly property int maxRow: Math.max(0, rows - 2)
            property int row: 0
            property int lastDir: 1
            // the wheel anywhere over the tiles or the ▲ ● ▼ column turns the pages: one page per notch
            // (angleDelta 120); a touchpad or a hi-res wheel sends many small deltas (sometimes only
            // pixelDelta), so they are summed up first
            WheelHandler {
                objectName: "tilesWheel"
                acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                property real acc: 0
                onWheel: (ev) => {
                    acc += ev.angleDelta.y !== 0 ? ev.angleDelta.y : ev.pixelDelta.y * 4
                    if (Math.abs(acc) >= 120) {
                        tilesBox.go(acc < 0 ? 1 : -1)
                        acc = 0
                    }
                }
            }
            function go(d) {
                const r = Math.max(0, Math.min(maxRow, row + d))
                if (r === row) return
                lastDir = d > 0 ? 1 : -1
                row = r
                pageIn.restart()
            }

            RowLayout {
                anchors.fill: parent
                spacing: 10
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    // the page in view: always a plain 2 × 2 grid; a page change slides + fades it in
                    GridLayout {
                        id: grid
                        anchors.fill: parent
                        columns: 2
                        rowSpacing: 12
                        columnSpacing: 12
                        transform: Translate { id: slide }
                        Repeater {
                            model: tilesBox.tiles.slice(tilesBox.row * 2, tilesBox.row * 2 + 4)
                            delegate: Tile {
                                id: tl
                                required property var modelData
                                caption: modelData.caption; value: modelData.value; unit: modelData.unit; note: modelData.note
                                badge: modelData.badge || "24 h"
                                precipSwitch: modelData.key === "precip"
                                Layout.columnSpan: modelData.wide ? 2 : 1
                                readonly property bool isMoon: modelData.key === "moon"
                                noteRight: isMoon ? width * 0.5 : 0
                                readonly property var vals: modelData.series ? v.series(modelData.series) : []
                                // tiles with a map layer open the map, the Moon tile opens its big view
                                clickable: !!tl.modelData.map || tl.isMoon
                                onTapped: tl.isMoon ? v.openMoon() : v.openMap(tl.modelData.map)
                                border.color: tl.hovered ? Theme.accent : Theme.glassLine
                                UiIcon {
                                    visible: !!tl.modelData.map
                                    // same corner in every tile (the wind arrow circle sits higher, centred on the right)
                                    anchors { right: parent.right; bottom: parent.bottom }
                                    width: 15; height: 15; color: tl.hovered ? Theme.accent : Theme.fg3; name: "map"
                                }
                                Loader {                    // only the Moon tile builds its sky
                                    active: tl.isMoon
                                    anchors.fill: parent
                                    sourceComponent: MoonSky { moon: v.moon; arcTop: -tl.height * 0.42 }
                                }
                                Sparkline {
                                    visible: !tl.isMoon
                                    anchors.fill: parent
                                    anchors.rightMargin: tl.modelData.key === "wind" ? 38 : 0
                                    values: tl.vals
                                    tint: tl.modelData.tint
                                    bars: tl.modelData.bars === true
                                    minSpan: tl.modelData.minSpan || 1
                                    minValue: tl.modelData.min === undefined ? NaN : tl.modelData.min
                                    maxValue: tl.modelData.max !== undefined ? tl.modelData.max
                                              : tl.modelData.min === undefined ? NaN
                                              : Math.max(tl.modelData.minMax || (tl.modelData.bars ? 1 : 0.1),
                                                         Math.max.apply(null, tl.vals.filter(x => x !== null).concat([0])))
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: tl.modelData.key === "precip" && tl.vals.every(x => x === null || x < 0.05)
                                    text: v.tr(v.snowMode ? "chart.nosnow" : "chart.dry"); color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 12
                                }
                                Rectangle {
                                    visible: tl.modelData.key === "wind"
                                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                    width: 30; height: 30; radius: 15; color: "transparent"; border.color: Theme.hair; border.width: 2
                                    UiIcon { anchors.centerIn: parent; name: "arrow"; width: 16; height: 16; color: Theme.wind
                                             rotation: (v.cur.windDeg || 0) + 180 }
                                }
                            }
                        }
                    }
                    ParallelAnimation {
                        id: pageIn
                        NumberAnimation { target: grid; property: "opacity"; from: 0.2; to: 1; duration: 240; easing.type: Easing.OutCubic }
                        NumberAnimation { target: slide; property: "y"; from: tilesBox.lastDir * 28; to: 0; duration: 260; easing.type: Easing.OutCubic }
                    }
                }
                // ▲ ● ● ▼
                ColumnLayout {
                    Layout.fillHeight: true
                    spacing: 8
                    Item { Layout.fillHeight: true }
                    IconButton {
                        glyph: "chevron"; size: 38; iconSize: 18; rotation: 180
                        tip: v.tr("tiles.prev")
                        enabled: tilesBox.row > 0; opacity: enabled ? 1 : 0.4
                        background: Rectangle { radius: 19; color: parent.hovered ? Theme.glassStrong : Theme.glass; border.color: Theme.glassLine }
                        onClicked: tilesBox.go(-1)
                    }
                    Repeater {
                        model: tilesBox.maxRow + 1
                        delegate: Rectangle {
                            required property int index
                            Layout.alignment: Qt.AlignHCenter
                            width: 7; height: index === tilesBox.row ? 18 : 7; radius: 3.5
                            color: index === tilesBox.row ? Theme.accent : Theme.fg3
                            Behavior on height { NumberAnimation { duration: 200 } }
                        }
                    }
                    IconButton {
                        glyph: "chevron"; size: 38; iconSize: 18
                        tip: v.tr("tiles.next")
                        enabled: tilesBox.row < tilesBox.maxRow; opacity: enabled ? 1 : 0.4
                        background: Rectangle { radius: 19; color: parent.hovered ? Theme.glassStrong : Theme.glass; border.color: Theme.glassLine }
                        onClicked: tilesBox.go(1)
                    }
                    Item { Layout.fillHeight: true }
                }
            }
        }

        // ---- coming days (as many as fit)
        GlassCard {
            id: week
            Layout.rowSpan: 2
            Layout.preferredWidth: 330
            Layout.fillHeight: true
            readonly property int fit: Math.max(3, Math.min(v.days.length, Math.floor((height - 56) / 58)))
            readonly property var shown: v.days.slice(0, fit)
            readonly property real lo: Math.min.apply(null, shown.map(d => d.loRaw === null ? 99 : d.loRaw).concat([99]))
            readonly property real hi: Math.max.apply(null, shown.map(d => d.hiRaw === null ? -99 : d.hiRaw).concat([-99]))
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 2
                Caption { text: v.tr("w.daysN"); Layout.bottomMargin: 4; Layout.leftMargin: 4 }
                Repeater {
                    model: week.shown
                    delegate: Rectangle {
                        id: dr
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        Layout.preferredHeight: 56
                        radius: 12
                        color: hov.hovered ? Theme.glassStrong : "transparent"
                        HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: v.dayClicked(dr.index) }
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 6; anchors.rightMargin: 6
                            spacing: 8
                            Text { text: dr.modelData.label; color: Theme.fg; font.family: Theme.uiFont; font.pixelSize: 14
                                   font.weight: Font.DemiBold; Layout.preferredWidth: 74; elide: Text.ElideRight }
                            WeatherIcon { name: dr.modelData.icon; size: 30; opacity: dr.modelData.lowConfidence ? 0.6 : 1 }
                            Text { text: (dr.modelData.chanceRaw || 0) >= 30 ? dr.modelData.chance + "%" : ""; color: Theme.rain
                                   font.family: Theme.uiFont; font.pixelSize: 11; font.weight: Font.DemiBold; Layout.preferredWidth: 30 }
                            Text { text: dr.modelData.lo + "°"; color: Theme.fg3; font.family: Theme.displayFont; font.pixelSize: 14
                                   horizontalAlignment: Text.AlignRight; Layout.preferredWidth: 30 }
                            Rectangle {
                                Layout.fillWidth: true; height: 6; radius: 3; color: Theme.hair
                                Rectangle {
                                    readonly property real span: Math.max(1, week.hi - week.lo)
                                    visible: dr.modelData.loRaw !== null && dr.modelData.hiRaw !== null
                                    x: (dr.modelData.loRaw - week.lo) / span * parent.width
                                    width: Math.max(6, (dr.modelData.hiRaw - dr.modelData.loRaw) / span * parent.width)
                                    height: parent.height; radius: 3
                                    gradient: Gradient { orientation: Gradient.Horizontal
                                        GradientStop { position: 0; color: "#60a5fa" } GradientStop { position: 0.5; color: "#facc15" }
                                        GradientStop { position: 1; color: "#fb923c" } }
                                }
                            }
                            Text { text: dr.modelData.hi + "°"; color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 14
                                   Layout.preferredWidth: 30; horizontalAlignment: Text.AlignRight }
                        }
                    }
                }
                Item { Layout.fillHeight: true }
            }
        }

        // ---- next 24 hours
        GlassCard {
            Layout.columnSpan: 2
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 190
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 4
                RowLayout {
                    Caption { text: v.tr("w.next24"); Layout.fillWidth: true }
                    Repeater {
                        model: [[Theme.temp, "w.legend.temp"], v.snowMode ? [Theme.snow, "pk.snow"] : [Theme.rain, "w.precip"], [Theme.wind, "w.wind"], [Theme.cloud, "w.clouds"]]
                        delegate: Row {
                            required property var modelData
                            spacing: 5
                            Rectangle { width: 12; height: 3; radius: 1.5; color: parent.modelData[0]; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: v.tr(parent.modelData[1]); color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 12 }
                        }
                    }
                }
                Meteogram {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    hours: v.hours24
                    compact: true
                }
            }
        }
    }
}
