import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes
import "../components"

// Weather map: offline base map (Natural Earth, GeoNames towns), forecast fields from an
// Open-Meteo grid (precipitation, temperature, wind with moving particles, clouds) hour by hour
// for 24 h, and the last ~2 h of real radar (RainViewer) before "now" for precipitation.
GlassCard {
    id: mv
    property string mapLayer: "precip"
    property real span: 5.0                       // degrees of longitude across the map
    property real tt: 0                           // hours from now (−2 … 24)
    property bool playing: false
    readonly property var m: App.map || ({})
    readonly property bool ready: m.state === "ready"
    readonly property var hours: m.hours || []
    // the rain/snow switch: the Precipitation layer draws fresh snow (cm/h) on the snow side; radar is rain only
    readonly property bool snowMode: App.precipMode === "snow"
    readonly property string fieldLayer: mapLayer === "precip" && snowMode ? "snow" : mapLayer
    readonly property bool radarOn: mapLayer === "precip" && !snowMode && m.hasRadar === true
    readonly property real minT: radarOn ? -2 : 0
    readonly property real maxT: Math.max(1, hours.length - 1)
    readonly property int h0: Math.max(0, Math.min(hours.length - 2, Math.floor(Math.max(0, tt))))
    readonly property real frac: Math.max(0, Math.min(1, Math.max(0, tt) - h0))
    readonly property var frames: m.radarFrames || []
    readonly property real nowEpoch: hours.length ? hours[0].time : Date.now() / 1000
    readonly property int frameIdx: {
        if (!frames.length) return -1
        const want = Date.now() / 1000 + tt * 3600
        let best = 0
        for (let i = 1; i < frames.length; i++)
            if (Math.abs(frames[i].time - want) < Math.abs(frames[best].time - want)) best = i
        return best
    }
    readonly property bool showRadar: radarOn && tt < 0.1 && frameIdx >= 0
    // real lightning of the last 30 min (EUMETSAT) on the storm layer, at "now"
    readonly property var lt: App.lightning || ({})
    readonly property bool showLightning: ready && mapLayer === "storm" && tt < 0.5 && !!(m.proj && m.proj.k)
    function merc(lat) {
        const l = Math.max(-85, Math.min(85, lat))
        return Math.log(Math.tan(Math.PI / 4 + l * Math.PI / 360)) * 180 / Math.PI
    }
    function ageColor(age) { return age < 5 ? "#fff3a0" : age < 10 ? "#facc15" : age < 20 ? "#fb923c" : "#e11d48" }
    function tr(k) { return App.lang, App.t(k) }
    readonly property int hi: Math.max(0, Math.min(hours.length - 1, Math.round(Math.max(0, tt))))
    // a value of the shown layer, formatted for a label ("" when unknown)
    function fmt(layer, v) {
        if (v === null || v === undefined) return ""
        const pl = App.lang === "pl"
        // round first: −0.3 °C must read "0", never "−0" (toFixed keeps the sign of a negative zero)
        const n = (x, d) => {
            const f = Math.pow(10, d)
            let r = Math.round(x * f) / f
            if (r === 0) r = 0                       // −0 → 0
            let s = r.toFixed(d); if (pl) s = s.replace(".", ","); return s.replace("-", "−")
        }
        if (layer === "temp") return n(v, 0) + "°"
        if (layer === "precip") return v < 0.015 ? "0 mm" : v < 0.05 ? "< " + n(0.1, 1) + " mm" : n(v, 1) + " mm"
        if (layer === "snow") return v < 0.05 ? "0 cm" : n(v, 1) + " cm"
        if (layer === "wind") return n(v, 0) + " km/h"
        if (layer === "clouds") return n(v, 0) + "%"
        return ""
    }
    function valueAt(values) {
        const arr = values ? values[fieldLayer] : null
        return arr && arr.length > hi ? fmt(fieldLayer, arr[hi]) : ""
    }

    onVisibleChanged: if (visible) reload()
    function reload() {
        if (canvasArea.width > 50 && canvasArea.height > 50)
            App.loadMap(Math.round(canvasArea.width), Math.round(canvasArea.height), span)
    }
    Timer { id: resizeLater; interval: 350; onTriggered: mv.reload() }
    onSpanChanged: reload()
    // three zoom steps (degrees of longitude across): 10 → 5 → 2.5
    function zoomIn() { if (span > 2.1) span = span > 6 ? 5 : 2.5 }
    function zoomOut() { if (span < 9) span = span < 3 ? 5 : 10 }
    onMapLayerChanged: if (tt < minT) tt = minT
    Connections { target: App; function onLocationChanged() { if (mv.visible) resizeLater.restart() } }

    // playback: 24 h in about 30 s, only while the window can be seen
    Timer {
        interval: 66
        repeat: true
        running: mv.visible && mv.playing && Theme.animate && mv.ready
        onTriggered: {
            mv.tt += mv.tt < 0 ? 0.03 : 0.05
            if (mv.tt > mv.maxT) mv.tt = mv.minT
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 10

        // ---- the map
        Item {
            id: canvasArea
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            onWidthChanged: resizeLater.restart()
            onHeightChanged: resizeLater.restart()

            // mouse wheel / touchpad: one zoom step per notch (120), then a short pause, because
            // every step loads a new map (a fast wheel must not skip from 10° to 2.5° at once)
            WheelHandler {
                id: wheelZoom
                objectName: "mapWheelZoom"
                property real acc: 0
                acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                onWheel: (ev) => {
                    if (wheelPause.running) { acc = 0; return }
                    acc += ev.angleDelta.y
                    if (Math.abs(acc) < 120) return
                    if (acc > 0) mv.zoomIn(); else mv.zoomOut()
                    acc = 0
                    wheelPause.restart()
                }
            }
            Timer { id: wheelPause; interval: 450 }
            readonly property real sx: mv.ready && mv.m.w ? width / mv.m.w : 1
            readonly property real sy: mv.ready && mv.m.h ? height / mv.m.h : 1

            Rectangle { anchors.fill: parent; radius: 14; color: Theme.dark ? "#0e1a2f" : "#cfe2f4" }   // sea

            Item {                         // everything in the map's own pixels, scaled while a resize reloads
                id: world
                width: mv.m.w || canvasArea.width
                height: mv.m.h || canvasArea.height
                transform: Scale { xScale: canvasArea.sx; yScale: canvasArea.sy }
                visible: mv.ready

                Shape {
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeColor: "transparent"
                        fillRule: ShapePath.WindingFill      // overlapping cell pieces must not cancel out
                        fillColor: Theme.dark ? "#1b2338" : "#f3f1ec"
                        PathSvg { path: (mv.m.base || {}).land || "" }
                    }
                    ShapePath {
                        strokeColor: "transparent"
                        fillRule: ShapePath.WindingFill
                        fillColor: Theme.dark ? "#0e1a2f" : "#cfe2f4"
                        PathSvg { path: (mv.m.base || {}).lake || "" }
                    }
                }

                // forecast field: one picture, values interpolated in time (6 steps per hour) by the
                // image provider; it keeps the old picture until the next one is ready → no blinking
                Image {
                    visible: mv.m.hasGrid === true && !mv.showRadar
                    x: (mv.m.gridRect || {}).x || 0; y: (mv.m.gridRect || {}).y || 0
                    width: (mv.m.gridRect || {}).w || 0; height: (mv.m.gridRect || {}).h || 0
                    smooth: true; cache: true; asynchronous: true; retainWhileLoading: true
                    readonly property int step: Math.min(5, Math.round(mv.frac * 6))
                    source: mv.ready && mv.m.hasGrid
                            ? "image://wnyfield/" + mv.fieldLayer + "/" + mv.h0 + "/" + step + "/" + mv.m.version : ""
                }

                // radar (past ~2 h): RainViewer tiles, zoom 7, colour scheme 2, smoothed
                Repeater {
                    model: mv.showRadar ? (mv.m.tiles || []) : []
                    delegate: Image {
                        required property var modelData
                        x: modelData.px; y: modelData.py; width: modelData.pw; height: modelData.ph
                        smooth: true; opacity: 0.85; asynchronous: true; retainWhileLoading: true
                        source: mv.m.radarHost + mv.frames[mv.frameIdx].path + "/512/" + modelData.z + "/"
                                + modelData.x + "/" + modelData.y + "/2/1_0.png"
                    }
                }

                // coast and borders above the colour fields, so the map stays readable
                Shape {
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeColor: Theme.dark ? Qt.rgba(0.55, 0.7, 0.95, 0.45) : Qt.rgba(0.25, 0.4, 0.6, 0.45)
                        strokeWidth: 1.1; fillColor: "transparent"
                        PathSvg { path: (mv.m.base || {}).coast || "" }
                    }
                    ShapePath {
                        strokeColor: Theme.dark ? Qt.rgba(1, 1, 1, 0.25) : Qt.rgba(0.3, 0.2, 0.4, 0.35)
                        strokeWidth: 1; fillColor: "transparent"; strokeStyle: ShapePath.DashLine; dashPattern: [4, 3]
                        PathSvg { path: (mv.m.base || {}).border || "" }
                    }
                }

                // real lightning: one dot per ~3 km cell, colour by age, the newest pulse
                Repeater {
                    model: mv.showLightning ? (mv.lt.cells || []) : []
                    delegate: Item {
                        id: strike
                        required property var modelData
                        readonly property var pr: mv.m.proj
                        x: (modelData.lon - pr.lon0) * pr.k + mv.m.w / 2
                        y: (pr.m0 - mv.merc(modelData.lat)) * pr.k + mv.m.h / 2
                        readonly property real r: 3 + Math.min(4, modelData.level * 0.25)
                        readonly property bool fresh: modelData.age < 5
                        Rectangle {                    // pulse around the newest strikes
                            visible: strike.fresh
                            readonly property real ph: (Theme.t / 1.6 + (strike.x * 0.013) % 1) % 1
                            width: 2 * strike.r; height: width; radius: width / 2
                            x: -width / 2; y: -height / 2
                            color: "transparent"; border.width: 1.5; border.color: "#fff3a0"
                            scale: 1 + 2.2 * ph; opacity: Theme.animate ? 0.9 * (1 - ph) : 0
                        }
                        Rectangle {
                            width: 2 * strike.r; height: width; radius: width / 2
                            x: -width / 2; y: -height / 2
                            color: mv.ageColor(strike.modelData.age)
                            opacity: strike.modelData.age < 20 ? 1 : 0.75
                            border.width: 1; border.color: Theme.dark ? Qt.rgba(0, 0, 0, 0.55) : Qt.rgba(0.25, 0.1, 0.05, 0.55)
                        }
                    }
                }

                // towns
                Repeater {
                    model: (mv.m.base || {}).towns || []
                    delegate: Item {
                        required property var modelData
                        x: modelData.x; y: modelData.y
                        Rectangle { x: -3; y: -3; width: 6; height: 6; radius: 3; color: Theme.fg2 }
                        Text {
                            x: 6; y: -9
                            readonly property string val: mv.mapLayer !== "storm" && !mv.showRadar ? mv.valueAt(parent.modelData.values) : ""
                            text: parent.modelData.name + (val ? "  " + val : "")
                            color: Theme.fg
                            font.family: Theme.uiFont; font.pixelSize: parent.modelData.big ? 14 : 12
                            font.weight: parent.modelData.big ? Font.DemiBold : Font.Normal
                            style: Text.Outline; styleColor: Theme.dark ? Qt.rgba(0, 0, 0, 0.55) : Qt.rgba(1, 1, 1, 0.8)
                        }
                    }
                }
            }

            // wind particles (own pixels, on top of the field)
            Canvas {
                id: wind
                anchors.fill: parent
                visible: mv.mapLayer === "wind" && mv.ready && mv.m.hasGrid === true
                renderStrategy: Canvas.Cooperative
                property var parts: []
                readonly property int count: Math.round(Math.min(900, width * height / 1400))
                function sample(px, py) {
                    const g = mv.m.gridRect, wv = mv.m.wind
                    if (!g || !wv || !wv.length) return [0, 0]
                    const n = 9
                    const gx = (px / canvasArea.sx - g.x) / g.w * (n - 1)
                    const gy = (py / canvasArea.sy - g.y) / g.h * (n - 1)
                    if (gx < 0 || gy < 0 || gx > n - 1 || gy > n - 1) return [0, 0]
                    const j = Math.min(n - 2, Math.floor(gx)), i = Math.min(n - 2, Math.floor(gy))
                    const fx = gx - j, fy = gy - i
                    function at(arr) {
                        const a = arr[i * n + j], b = arr[i * n + j + 1], c = arr[(i + 1) * n + j], d = arr[(i + 1) * n + j + 1]
                        return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy
                    }
                    const A = wv[mv.h0], B = wv[Math.min(wv.length - 1, mv.h0 + 1)]
                    return [at(A.u) * (1 - mv.frac) + at(B.u) * mv.frac, at(A.v) * (1 - mv.frac) + at(B.v) * mv.frac]
                }
                function respawn(p) { p.x = Math.random() * width; p.y = Math.random() * height; p.age = Math.floor(Math.random() * 60) }
                onPaint: {
                    const ctx = getContext("2d")
                    if (parts.length !== count) {
                        parts = []
                        for (let k = 0; k < count; k++) { const p = {}; respawn(p); parts.push(p) }
                        ctx.clearRect(0, 0, width, height)
                    }
                    ctx.globalCompositeOperation = "destination-out"
                    ctx.fillStyle = "rgba(0,0,0,0.10)"
                    ctx.fillRect(0, 0, width, height)
                    ctx.globalCompositeOperation = "source-over"
                    ctx.strokeStyle = Theme.dark ? "rgba(235,245,255,0.75)" : "rgba(20,60,90,0.55)"
                    ctx.lineWidth = 1.3
                    ctx.beginPath()
                    const scale = 0.09
                    for (let k = 0; k < parts.length; k++) {
                        const p = parts[k]
                        const w = sample(p.x, p.y)
                        const nx = p.x + w[0] * scale, ny = p.y + w[1] * scale
                        ctx.moveTo(p.x, p.y); ctx.lineTo(nx, ny)
                        p.x = nx; p.y = ny; p.age++
                        if (p.age > 90 || nx < 0 || ny < 0 || nx > width || ny > height) respawn(p)
                    }
                    ctx.stroke()
                }
                Timer {
                    interval: 50; repeat: true
                    running: wind.visible && Theme.animate && mv.visible
                    onTriggered: wind.requestPaint()
                }
            }

            // 100 km around you (storms)
            Rectangle {
                visible: mv.ready && mv.mapLayer === "storm"
                readonly property real r: (mv.m.ringPx || 0) * canvasArea.sx
                x: canvasArea.width / 2 - r; y: canvasArea.height / 2 - r; width: 2 * r; height: 2 * r; radius: r
                color: "transparent"; border.width: 2
                border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.45) : Qt.rgba(0.2, 0.15, 0.45, 0.45)
                Text {
                    anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 4 }
                    text: mv.tr("storm.ring"); color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 11
                }
            }
            // you are here, with the shown value
            Item {
                x: canvasArea.width / 2; y: canvasArea.height / 2
                visible: mv.ready
                Rectangle {
                    readonly property string val: !mv.showRadar ? mv.valueAt(mv.m.here) : ""
                    visible: val.length > 0
                    x: 16; y: -15
                    width: valT.implicitWidth + 20; height: 30; radius: 15
                    color: Theme.popup; border.color: Theme.accent; border.width: 1.5
                    Text {
                        id: valT; anchors.centerIn: parent; text: parent.val
                        color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 16; font.weight: Font.DemiBold
                    }
                }
                Rectangle {
                    x: -14; y: -14; width: 28; height: 28; radius: 14
                    color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.25)
                    scale: 0.8 + 0.4 * (0.5 + 0.5 * Math.sin(Theme.t * 2))
                }
                Rectangle { x: -6; y: -6; width: 12; height: 12; radius: 6; color: Theme.accent; border.color: "white"; border.width: 2 }
            }

            // layer switcher
            Rectangle {
                id: layerBox
                anchors { left: parent.left; top: parent.top; margins: 12 }
                radius: 12; color: Theme.popup; border.color: Theme.glassLine
                implicitWidth: layerRow.implicitWidth + 8; implicitHeight: 36
                Row {
                    id: layerRow
                    anchors.centerIn: parent
                    spacing: 2
                    Repeater {
                        model: ["precip", "temp", "wind", "clouds", "storm"]
                        delegate: AbstractButton {
                            id: lb
                            required property string modelData
                            readonly property bool on: mv.mapLayer === modelData
                            implicitWidth: lbText.implicitWidth + 24; implicitHeight: 28
                            onClicked: mv.mapLayer = modelData
                            background: Rectangle {
                                radius: 9; color: "transparent"
                                gradient: lb.on ? lg : null
                                Gradient { id: lg; orientation: Gradient.Horizontal
                                    GradientStop { position: 0; color: Theme.gradA } GradientStop { position: 1; color: Theme.gradB } }
                            }
                            contentItem: Text {
                                id: lbText
                                text: mv.tr("map.layer." + lb.modelData)
                                color: lb.on ? "white" : Theme.fg2
                                font.family: Theme.uiFont; font.pixelSize: 13; font.weight: lb.on ? Font.DemiBold : Font.Medium
                                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }
                }
            }
            // rain / snow for the Precipitation layer (the same switch as everywhere else)
            Rectangle {
                visible: mv.mapLayer === "precip"
                anchors { left: layerBox.right; leftMargin: 8; verticalCenter: layerBox.verticalCenter }
                radius: 12; color: Theme.popup; border.color: Theme.glassLine
                implicitWidth: mapSwitch.implicitWidth + 8; implicitHeight: 36
                PrecipSwitch { id: mapSwitch; anchors.centerIn: parent }
            }

            // zoom
            Column {
                anchors { right: parent.right; top: parent.top; margins: 12 }
                spacing: 6
                IconButton {
                    glyph: "plus"; tip: mv.tr("map.zoomIn"); size: 36
                    background: Rectangle { radius: 18; color: Theme.popup; border.color: Theme.glassLine }
                    enabled: mv.span > 2.1; opacity: enabled ? 1 : 0.4
                    onClicked: mv.zoomIn()
                }
                IconButton {
                    glyph: "min"; tip: mv.tr("map.zoomOut"); size: 36
                    background: Rectangle { radius: 18; color: Theme.popup; border.color: Theme.glassLine }
                    enabled: mv.span < 9; opacity: enabled ? 1 : 0.4
                    onClicked: mv.zoomOut()
                }
            }

            // storms: summary for 100 km / 24 h
            Rectangle {
                visible: mv.ready && mv.mapLayer === "storm" && !!mv.m.storm
                anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 34 }
                width: Math.min(canvasArea.width - 40, 560); radius: 14
                implicitHeight: stCol.implicitHeight + 20
                color: Theme.popup; border.color: (mv.m.storm || {}).any ? Theme.warn : Theme.glassLine
                ColumnLayout {
                    id: stCol
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 14 }
                    spacing: 4
                    Text { text: (mv.m.storm || {}).text || ""; color: Theme.fg; font.family: Theme.uiFont; font.pixelSize: 14
                           font.weight: Font.DemiBold; wrapMode: Text.WordWrap; Layout.fillWidth: true; visible: text.length > 0 }
                    Rectangle { Layout.fillWidth: true; Layout.topMargin: 4; Layout.bottomMargin: 2; height: 1; color: Theme.hair
                                visible: ((mv.m.storm || {}).text || "").length > 0 }
                    RowLayout {                    // real lightning (EUMETSAT)
                        Layout.fillWidth: true
                        spacing: 8
                        UiIcon { name: "bolt"; width: 16; height: 16; color: (mv.lt.any ? Theme.warn : Theme.fg3)
                                 Layout.alignment: Qt.AlignTop }
                        Text {
                            objectName: "lightningText"
                            text: mv.lt.text || mv.tr("lightning.loading")
                            color: Theme.fg; font.family: Theme.uiFont; font.pixelSize: 13
                            font.weight: mv.lt.any ? Font.DemiBold : Font.Normal
                            wrapMode: Text.WordWrap; Layout.fillWidth: true
                        }
                    }
                    Row {
                        visible: mv.lt.state === "ready"
                        spacing: 6
                        Text { text: mv.tr("lightning.legend"); color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 11 }
                        Repeater {
                            model: [[2, "0–5"], [7, "5–10"], [15, "10–20"], [25, "20–30"]]
                            delegate: Row {
                                required property var modelData
                                spacing: 4
                                Rectangle { width: 9; height: 9; radius: 4.5; color: mv.ageColor(parent.modelData[0])
                                            border.width: 1; border.color: Qt.rgba(0, 0, 0, 0.4); anchors.verticalCenter: parent.verticalCenter }
                                Text { text: parent.modelData[1]; color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 11 }
                            }
                        }
                    }
                    Text { text: mv.tr("storm.note"); color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 11
                           wrapMode: Text.WordWrap; Layout.fillWidth: true }
                }
            }

            // loading / notes
            Rectangle {
                visible: mv.m.state === "loading" || mv.m.state === "error" || (mv.m.note || "").length > 0
                anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 58 }
                radius: 10; color: Theme.popup; border.color: Theme.glassLine
                implicitWidth: noteT.implicitWidth + 24; implicitHeight: noteT.implicitHeight + 14
                Text {
                    id: noteT; anchors.centerIn: parent
                    text: mv.m.state === "loading" ? mv.tr("map.loading") : mv.m.state === "error" ? (mv.m.error || "") : (mv.m.note || "")
                    color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 12
                }
            }

            Text {
                anchors { right: parent.right; bottom: parent.bottom; margins: 8 }
                text: mv.tr("map.attrib") + (mv.radarOn ? " · " + mv.tr("map.attrib.radar") : "")
                      + (mv.mapLayer === "storm" && App.lightningOn ? " · " + mv.tr("lightning.attrib") : "")
                color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 10
                style: Text.Outline; styleColor: Theme.dark ? Qt.rgba(0, 0, 0, 0.5) : Qt.rgba(1, 1, 1, 0.8)
            }
        }

        // ---- time line
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            IconButton {
                id: playBtn
                size: 40
                tip: mv.playing ? mv.tr("map.pause") : mv.tr("map.play")
                background: Rectangle {
                    radius: 20
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: Theme.gradA } GradientStop { position: 1; color: Theme.gradB } }
                }
                contentItem: Item {
                    Shape {
                        anchors.centerIn: parent; width: 16; height: 16
                        preferredRendererType: Shape.CurveRenderer
                        ShapePath {
                            strokeColor: "transparent"; fillColor: "white"
                            PathSvg { path: mv.playing ? "M3 2h4v12H3z M9 2h4v12H9z" : "M4 2l10 6-10 6z" }
                        }
                    }
                }
                onClicked: { if (mv.tt >= mv.maxT - 0.01) mv.tt = mv.minT; mv.playing = !mv.playing }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: mv.showRadar ? mv.tr("map.radar") + " · " + (mv.tt > -0.05 ? mv.tr("map.now") : App.tf("map.ago", Math.round(-mv.tt * 60)))
                            : mv.hours.length ? (mv.tt < 0.5 ? mv.tr("map.now") + " · " : "") + mv.hours[Math.round(Math.max(0, mv.tt))].day + " "
                                                + mv.hours[Math.round(Math.max(0, mv.tt))].label : ""
                        color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 16; font.weight: Font.Medium
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: mv.showRadar ? mv.tr("map.radar") : mv.tr("map.forecast")
                        color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 11; font.capitalization: Font.AllUppercase
                        font.letterSpacing: 1
                    }
                }
                Slider {
                    id: slider
                    Layout.fillWidth: true
                    from: mv.minT; to: mv.maxT
                    value: mv.tt
                    onMoved: { mv.playing = false; mv.tt = value }
                    background: Rectangle {
                        x: slider.leftPadding; y: slider.topPadding + slider.availableHeight / 2 - 3
                        width: slider.availableWidth; height: 6; radius: 3; color: Theme.hair
                        Rectangle {                    // radar part of the time line
                            visible: mv.radarOn
                            width: parent.width * (0 - mv.minT) / (mv.maxT - mv.minT); height: 6; radius: 3
                            color: Qt.rgba(Theme.rain.r, Theme.rain.g, Theme.rain.b, 0.45)
                        }
                        Rectangle {
                            width: slider.visualPosition * parent.width; height: 6; radius: 3
                            gradient: Gradient { orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: Theme.gradA } GradientStop { position: 1; color: Theme.gradB } }
                            opacity: 0.7
                        }
                    }
                    handle: Rectangle {
                        x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
                        y: slider.topPadding + slider.availableHeight / 2 - height / 2
                        width: 18; height: 18; radius: 9; color: "white"; border.color: Theme.accent; border.width: 3
                    }
                }
            }
            // legend
            ColumnLayout {
                id: leg
                spacing: 3
                Layout.preferredWidth: 220
                readonly property var lg: ((mv.m.legends || {})[mv.fieldLayer]) || []
                Rectangle {
                    Layout.fillWidth: true; height: 8; radius: 4
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: leg.lg.length ? leg.lg[0].color : "transparent" }
                        GradientStop { position: 0.5; color: leg.lg.length ? leg.lg[Math.floor(leg.lg.length / 2)].color : "transparent" }
                        GradientStop { position: 1.0; color: leg.lg.length ? leg.lg[leg.lg.length - 1].color : "transparent" }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Text { text: mv.mapLayer === "storm" ? mv.tr("storm.low") : leg.lg.length ? String(leg.lg[0].value).replace("-", "−") : ""
                           color: Theme.fg3; font.pixelSize: 11 }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: mv.fieldLayer === "snow" ? "cm/h" : mv.mapLayer === "precip" ? "mm/h" : mv.mapLayer === "temp" ? "°C" : mv.mapLayer === "wind" ? "km/h"
                            : mv.mapLayer === "storm" ? mv.tr("map.layer.storm") : "%"
                        color: Theme.fg3; font.pixelSize: 11
                    }
                    Item { Layout.fillWidth: true }
                    Text { text: mv.mapLayer === "storm" ? mv.tr("storm.high") : leg.lg.length ? String(leg.lg[leg.lg.length - 1].value) : ""
                           color: Theme.fg3; font.pixelSize: 11 }
                }
            }
        }
    }
}
