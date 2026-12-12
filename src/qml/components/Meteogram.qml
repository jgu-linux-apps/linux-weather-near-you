import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import "charts.js" as C

// Hour-by-hour meteogram (inspired by the classic ICM layout): hours + icons, temperature with
// feels like, precipitation bars with chance and cloud cover, wind with the gust band.
// All lines come from the forecast values; a missing value leaves a gap.
Item {
    id: m
    property var hours: []
    property bool compact: false             // Now view: 24 h, slimmer panels, fewer labels
    property int nowIndex: 0                 // column marked "now"; -1 for a future day
    readonly property int n: hours.length
    readonly property int every: compact ? (width / Math.max(1, n) < 44 ? 2 : 1) : (width / Math.max(1, n) < 30 ? 3 : 2)
    readonly property real leftPad: compact ? 4 : 38
    readonly property real rightPad: 4
    readonly property real step: (width - leftPad - rightPad) / Math.max(1, n)
    readonly property var units: App.view.units || ({ temp: "°C", wind: "km/h" })
    function xOf(i) { return leftPad + (i + 0.5) * step }
    function tr(k) { return App.lang, App.t(k) }

    readonly property var temp: hours.map(h => h.tempRaw)
    readonly property var feels: hours.map(h => h.feelsRaw)
    // the rain/snow switch: mm of precipitation or cm of fresh snow in the same panel
    readonly property bool snowMode: App.precipMode === "snow"
    readonly property color pcol: snowMode ? Theme.snow : Theme.rain
    readonly property var precip: hours.map(h => snowMode ? h.snowRaw : h.precipRaw)
    readonly property var chance: hours.map(h => h.chanceRaw)
    readonly property var wind: hours.map(h => h.windRaw)
    readonly property var gusts: hours.map(h => h.gustsRaw)
    readonly property bool hasData: C.count(temp) + C.count(precip) + C.count(wind) > 0
    property int hover: -1

    // Full view: day names get their own row above the hours, so "Jutro, 13 gru" never covers "00".
    readonly property real dayRowH: compact ? 0 : 16
    readonly property real headerH: (compact ? 44 : 50) + dayRowH
    // Full view: each panel keeps a caption strip at its top; lines and labels start below it.
    readonly property real captionH: compact ? 0 : 16
    readonly property real gap: compact ? 6 : 10
    readonly property real bodyH: height - headerH - 2 * gap
    readonly property real tempH: Math.round(bodyH * (compact ? 0.50 : 0.46))
    readonly property real precipH: Math.round(bodyH * (compact ? 0.25 : 0.27))
    readonly property real windH: bodyH - tempH - precipH

    // ---- shared background per panel: night shading + day separators
    component PanelBg: Item {
        id: pb
        width: m.width
        readonly property real lineTop: m.captionH   // separators and the now line skip the caption
        Repeater {
            model: m.n
            delegate: Rectangle {
                required property int index
                visible: !m.hours[index].isDay
                x: m.leftPad + index * m.step; width: m.step + 0.5; height: pb.height
                color: Theme.fg; opacity: Theme.dark ? 0.035 : 0.03
            }
        }
        Repeater {
            model: m.n
            delegate: Rectangle {
                required property int index
                visible: m.hours[index].dayStart && index > 0
                x: m.leftPad + index * m.step; y: pb.lineTop; width: 1; height: pb.height - pb.lineTop
                color: Theme.hair
            }
        }
        Rectangle { visible: m.nowIndex >= 0; x: m.xOf(Math.max(0, m.nowIndex)); y: pb.lineTop; width: 1.5; height: pb.height - pb.lineTop
                    color: Theme.accent; opacity: 0.55 }   // now
    }
    // a label on the now column sits on a small card, so the now line runs behind it, not through it
    component NowBacking: Rectangle {
        z: -1; anchors.fill: parent; anchors.margins: -2; anchors.leftMargin: -3; anchors.rightMargin: -3
        radius: 4; color: Theme.popup; opacity: 0.92
    }
    component PanelCaption: Text {
        color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 11; font.weight: Font.DemiBold
        font.letterSpacing: 0.8
    }
    component AxisLabels: Repeater {
        id: ax
        property var values: []
        property var yOf
        property string suffix: ""
        model: m.compact ? [] : values
        delegate: Text {
            required property real modelData
            x: 0; width: m.leftPad - 6; horizontalAlignment: Text.AlignRight
            y: ax.yOf(modelData) - 7
            text: App.lang === "pl" ? String(modelData).replace(".", ",").replace("-", "−") : String(modelData).replace("-", "−")
            color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 10
        }
    }

    // ---- header: hours, day names, icons
    Item {
        id: header
        width: m.width; height: m.headerH
        Repeater {
            model: m.n
            delegate: Item {
                id: hc
                required property int index
                readonly property var h: m.hours[index]
                x: m.leftPad + index * m.step; width: m.step; height: header.height
                visible: index % m.every === 0
                Text {
                    objectName: "hourLabel"
                    y: m.dayRowH
                    anchors.horizontalCenter: parent.horizontalCenter
                    // full view: "Teraz" lives in the day-name row, the hour row keeps the hour
                    text: hc.index === m.nowIndex && m.compact ? m.tr("w.now") : hc.h.hour.slice(0, 2)
                    color: hc.index === m.nowIndex ? Theme.accent : Theme.fg3
                    font.family: Theme.uiFont; font.pixelSize: 11; font.weight: Font.DemiBold
                }
                WeatherIcon { y: m.dayRowH + 16; anchors.horizontalCenter: parent.horizontalCenter; name: hc.h.icon; size: m.compact ? 24 : 28 }
            }
        }
        Text {            // "Teraz" on the same row as the day names, centred on the now line (full view)
            id: nowLabel
            objectName: "nowLabel"
            visible: !m.compact && m.nowIndex >= 0 && m.n > 0
            x: Math.max(0, m.xOf(Math.max(0, m.nowIndex)) - width / 2); y: -1
            text: m.tr("w.now")
            color: Theme.accent; font.family: Theme.uiFont; font.pixelSize: 11; font.weight: Font.DemiBold
        }
        Repeater {        // day names at midnight (full view)
            model: m.compact ? 0 : m.n
            delegate: Text {
                required property int index
                objectName: "dayLabel"
                visible: m.hours[index].dayStart && index > 0
                // a midnight right after "now" moves its name past the "Teraz" label
                x: Math.max(m.leftPad + index * m.step + 4, nowLabel.visible ? nowLabel.x + nowLabel.width + 10 : 0); y: -1
                text: m.hours[index].dayName
                color: Theme.accent; font.family: Theme.uiFont; font.pixelSize: 11; font.weight: Font.DemiBold
            }
        }
    }

    // ---- temperature + feels like
    Item {
        id: tp
        y: m.headerH + 2; width: m.width; height: m.tempH
        readonly property var r: C.range([m.temp, m.feels], 0.12, 4)
        readonly property real topY: 14 + m.captionH     // value labels sit 19 px above a point
        function yOf(v) { return topY + (1 - (v - r.min) / (r.max - r.min)) * (height - topY - 8) }
        PanelBg { height: tp.height }
        Repeater {
            model: m.compact ? [] : C.ticks(tp.r.min, tp.r.max, 4)
            delegate: Rectangle { required property real modelData; x: m.leftPad; width: m.width - m.leftPad; height: 1
                                  y: tp.yOf(modelData); color: Theme.hair }
        }
        AxisLabels { values: C.ticks(tp.r.min, tp.r.max, 4); yOf: tp.yOf }
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: "transparent"
                fillGradient: LinearGradient {
                    x1: 0; y1: 0; x2: 0; y2: tp.height
                    GradientStop { position: 0; color: Qt.rgba(Theme.temp.r, Theme.temp.g, Theme.temp.b, Theme.dark ? 0.22 : 0.26) }
                    GradientStop { position: 1; color: Qt.rgba(Theme.temp.r, Theme.temp.g, Theme.temp.b, 0) }
                }
                PathSvg { path: C.area(m.temp, m.xOf, tp.yOf, tp.height) }
            }
            ShapePath {
                strokeColor: Theme.feels; strokeWidth: 1.6; fillColor: "transparent"
                strokeStyle: ShapePath.DashLine; dashPattern: [3, 3]
                PathSvg { path: C.line(m.feels, m.xOf, tp.yOf) }
            }
            ShapePath {
                strokeColor: Theme.temp; strokeWidth: 2.6; fillColor: "transparent"
                capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                PathSvg { path: C.line(m.temp, m.xOf, tp.yOf) }
            }
        }
        Repeater {
            model: m.n
            delegate: Item {
                required property int index
                readonly property var v: m.temp[index]
                visible: index % m.every === 0 && v !== null && v !== undefined
                x: m.xOf(index); y: visible ? tp.yOf(v) : 0
                Rectangle { x: -3; y: -3; width: 6; height: 6; radius: 3; color: Theme.temp; visible: !m.compact }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter; y: -19
                    text: m.hours[parent.index].temp + "°"
                    NowBacking { visible: parent.parent.index === m.nowIndex }
                    color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 13; font.weight: Font.Medium
                }
            }
        }
        PanelCaption { x: m.leftPad + 4; y: 0; visible: !m.compact; text: m.tr("chart.temp") + " · " + m.units.temp }
    }

    // ---- precipitation bars + chance, cloud cover strip
    Item {
        id: pp
        y: tp.y + tp.height + m.gap; width: m.width; height: m.precipH
        readonly property real pmax: Math.max(m.compact ? 1 : 2, C.range([m.precip], 0, 0.1).max)
        readonly property real base: height - 8
        readonly property real barW: Math.max(2, m.step * 0.62)
        readonly property real topY: 14 + m.captionH
        function yOf(v) { return base - v / pmax * (base - topY) }
        function yChance(v) { return base - v / 100 * (base - topY) }
        PanelBg { height: pp.height }
        // the baseline and the cloud strip start at the first point too, like the lines and bars
        Rectangle { x: m.xOf(0); width: m.width - m.rightPad - m.xOf(0); y: pp.base; height: 1; color: Theme.hair }
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: "transparent"; fillColor: m.pcol     // opaque: the now line must not show through a bar
                PathSvg { path: C.bars(m.precip, m.xOf, pp.yOf, pp.base, pp.barW, m.xOf(0)) }
            }
            ShapePath {
                strokeColor: m.pcol; strokeWidth: 1.3; fillColor: "transparent"
                strokeStyle: ShapePath.DashLine; dashPattern: [1.5, 2.5]
                PathSvg { path: C.line(m.chance, m.xOf, pp.yChance) }
            }
        }
        Repeater {        // cloud cover: opacity = cover
            model: m.n
            delegate: Rectangle {
                required property int index
                readonly property var c: m.hours[index].cloudsRaw
                x: index === 0 ? m.xOf(0) : m.leftPad + index * m.step + 0.5
                width: index === 0 ? m.step / 2 - 0.5 : m.step - 1; y: pp.base + 3; height: 4; radius: 2
                color: Theme.cloud; opacity: c === null || c === undefined ? 0 : 0.1 + c / 100 * 0.75
            }
        }
        Repeater {
            model: m.n
            delegate: Text {
                required property int index
                readonly property var v: m.precip[index]
                visible: index % m.every === 0 && v !== null && v !== undefined && v >= 0.1
                // the first bar is cut at the first point (the now line): its label sits over what is left
                x: (index === 0 ? m.xOf(0) + pp.barW / 4 : m.xOf(index)) - width / 2; y: visible ? pp.yOf(v) - 15 : 0
                text: m.snowMode ? m.hours[index].snow : m.hours[index].precip
                NowBacking { visible: parent.index === m.nowIndex }
                color: m.pcol; font.family: Theme.uiFont; font.pixelSize: 10; font.weight: Font.DemiBold
            }
        }
        PanelCaption { x: m.leftPad + 4; y: 0; text: m.tr(m.snowMode ? "chart.snow" : "chart.precip"); visible: !m.compact }
        PrecipSwitch { visible: !m.compact; mini: true; anchors.right: parent.right; anchors.rightMargin: m.rightPad + 2; y: -4 }
        Text {
            readonly property bool none: C.count(m.precip) === 0
            readonly property bool dry: !none && m.precip.every(x => x === null || x === undefined || x < 0.05)
            visible: none || dry
            anchors.centerIn: parent; text: none ? m.tr("chart.nodata") : m.tr(m.snowMode ? "chart.nosnow" : "chart.dry")
            color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 12
        }
    }

    // ---- wind + gusts
    Item {
        id: wp
        y: pp.y + pp.height + m.gap; width: m.width; height: m.windH
        readonly property var r: C.range([m.wind, m.gusts], 0.05, 5)
        readonly property real topY: m.compact ? 4 : 16
        readonly property real base: height - (m.compact ? 16 : 18)
        function yOf(v) { return base - (v - Math.min(0, r.min)) / (r.max - Math.min(0, r.min)) * (base - topY) }
        PanelBg { height: wp.height }
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: "transparent"; fillColor: Qt.rgba(Theme.wind.r, Theme.wind.g, Theme.wind.b, Theme.dark ? 0.16 : 0.14)
                PathSvg { path: C.band(m.wind, m.gusts, m.xOf, wp.yOf) }
            }
            ShapePath {
                strokeColor: Theme.wind; strokeWidth: 1.1; fillColor: "transparent"; strokeStyle: ShapePath.DashLine; dashPattern: [4, 3]
                PathSvg { path: C.line(m.gusts, m.xOf, wp.yOf) }
            }
            ShapePath {
                strokeColor: Theme.wind; strokeWidth: 2.3; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                PathSvg { path: C.line(m.wind, m.xOf, wp.yOf) }
            }
        }
        Repeater {
            model: m.n
            delegate: Item {
                required property int index
                readonly property var h: m.hours[index]
                visible: index % m.every === 0 && h.windRaw !== null && h.windRaw !== undefined
                x: m.xOf(index); y: wp.base + 2
                UiIcon { x: -14; y: 1; name: "arrow"; width: 10; height: 10; color: Theme.wind; rotation: parent.h.windDeg + 180 }
                Text { x: -2; text: parent.h.wind; color: Theme.wind; font.family: Theme.uiFont; font.pixelSize: 11 }
            }
        }
        PanelCaption { x: m.leftPad + 4; y: 0; visible: !m.compact; text: m.tr("chart.wind") + " · " + m.units.wind }
    }

    // ---- hover read-out
    HoverHandler {
        id: hh
        onPointChanged: m.hover = hovered ? Math.max(0, Math.min(m.n - 1, Math.floor((point.position.x - m.leftPad) / m.step))) : -1
        onHoveredChanged: if (!hovered) m.hover = -1
    }
    Rectangle {
        visible: m.hover >= 0
        x: m.hover >= 0 ? m.xOf(m.hover) : 0; y: m.headerH; width: 1; height: m.height - m.headerH
        color: Theme.fg2; opacity: 0.5
    }
    Rectangle {
        id: tip
        visible: m.hover >= 0
        readonly property var h: m.hover >= 0 ? m.hours[m.hover] : ({})
        width: tipCol.implicitWidth + 20; height: tipCol.implicitHeight + 14
        x: m.hover < 0 ? 0 : Math.min(m.width - width - 2, Math.max(2, m.xOf(m.hover) + 10))
        y: m.headerH + 4
        radius: 10
        color: Theme.popup; border.color: Theme.glassLine
        Column {
            id: tipCol
            x: 10; y: 7; spacing: 2
            Text { text: (tip.h.dayName || "") + " · " + (tip.h.hour || ""); color: Theme.fg; font.pixelSize: 12; font.weight: Font.DemiBold }
            Text { text: (tip.h.condition || ""); color: Theme.fg2; font.pixelSize: 12 }
            Text { text: (tip.h.temp || "—") + m.units.temp + " · " + m.tr("w.feels").toLowerCase() + " " + (tip.h.feels || "—") + "°"
                   color: Theme.temp; font.pixelSize: 12 }
            Text { text: (m.snowMode ? (tip.h.snow || "—") + " cm" : (tip.h.precip || "—") + " mm") + " · " + (tip.h.chance || "—") + "%"
                   color: m.pcol; font.pixelSize: 12 }
            Text { text: (tip.h.wind || "—") + " " + m.units.wind + " · " + App.tf("w.gusts", (tip.h.gusts || "—")).toLowerCase() + " · " + (tip.h.windDir || "")
                   color: Theme.wind; font.pixelSize: 12 }
            Text { text: m.tr("w.clouds") + " " + (tip.h.clouds || "—") + "%"; color: Theme.cloud; font.pixelSize: 12 }
        }
    }

    Text {
        visible: !m.hasData
        anchors.centerIn: parent
        text: m.tr("chart.nodata"); color: Theme.fg3; font.family: Theme.displayFont; font.pixelSize: 16
    }
}
