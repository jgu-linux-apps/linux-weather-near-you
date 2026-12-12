import QtQuick

// Weather glyph from icons/weather/<name>.svg. With `animated` (and animations allowed) it gets
// a light motion layer driven by the shared clock Theme.t (no animations of its own, so it adds no
// extra frames): turning sun rays, floating clouds, falling drops/flakes, a lightning flicker,
// moving fog.
Item {
    id: w
    property string name: "clouds"
    property int size: 40
    property bool animated: false
    readonly property bool live: animated && Theme.animate
    // everything is drawn in one centred square (`box`), 48 units wide, so drops, flakes and fog
    // stay under the cloud even when a layout gives the icon less room than `size`
    readonly property real side: Math.min(width, height)
    readonly property real k: side / 48
    readonly property real t: live ? Theme.t : 0
    readonly property string base: !live ? name
        : (name === "rain" || name === "drizzle" || name === "sleet" || name === "snow") ? "_base-rain"
        : name === "storm" ? "_base-storm" : name === "fog" ? "_base-fog" : name
    readonly property bool floats: name === "clouds" || name === "partly-day" || name === "partly-night" || name === "moon"
    width: size
    height: size
    implicitWidth: size
    implicitHeight: size

    Item {
        id: box
        width: w.side
        height: w.side
        anchors.centerIn: parent

        Image {
            width: parent.width; height: parent.height      // not anchors: y floats the clouds
            source: w.base ? System.root + "icons/weather/" + w.base + ".svg" : ""
            sourceSize: Qt.size(w.size * 2, w.size * 2)
            fillMode: Image.PreserveAspectFit
            smooth: true
            rotation: w.live && w.name === "sun" ? (w.t / 40 % 1) * 360 : 0
            y: w.live && w.floats ? -0.75 * w.k * (1 + Math.sin(w.t / 5.2 * 2 * Math.PI)) : 0
        }

        // drops / flakes falling from under the cloud
        Repeater {
            model: w.live && (w.name === "rain" || w.name === "drizzle" || w.name === "sleet" || w.name === "snow" || w.name === "storm") ? 3 : 0
            delegate: Rectangle {
                required property int index
                readonly property bool flake: w.name === "snow" || (w.name === "sleet" && index === 1)
                readonly property bool fine: w.name === "drizzle"
                readonly property real p: ((w.t + index * 0.37) / (flake ? 2.4 : 0.9)) % 1
                // flakes sway a little as they fall; drops fall straight (slanted)
                x: (16 + index * 7.5 + (flake ? 1.4 * Math.sin((p + index * 0.3) * 2 * Math.PI) : 0)) * w.k
                y: (31 + (index % 2) * 3 + p * (flake ? 12 : 10)) * w.k
                width: flake ? 2.6 * w.k : (fine ? 1.2 : 1.6) * w.k
                height: flake ? width : (fine ? 2.8 : 4.4) * w.k
                radius: width / 2
                rotation: flake ? 0 : 15
                color: flake ? "#93c5fd" : (w.name === "storm" ? "#60a5fa" : "#3b82f6")
                opacity: 0.85 * (p < 0.15 ? p / 0.15 : p > 0.75 ? (1 - p) / 0.25 : 1)
            }
        }

        // lightning bolt flicker (storm)
        Image {
            visible: w.live && w.name === "storm"
            anchors.fill: parent
            source: System.root + "icons/weather/storm.svg"
            sourceSize: Qt.size(w.size * 2, w.size * 2)
            readonly property real s: w.t % 3
            opacity: s < 1.8 ? 0 : s < 1.9 ? 1 : s < 2.0 ? 0.25 : s < 2.6 ? 1 : (3 - s) / 0.4
        }

        // fog lines drifting
        Repeater {
            model: w.live && w.name === "fog" ? 3 : 0
            delegate: Rectangle {
                required property int index
                x: (10 + index * 2 + 1.5 * (1 + Math.sin(w.t / (4.4 + index) * 2 * Math.PI))) * w.k
                y: (31 + index * 5) * w.k
                width: (28 - index * 4) * w.k; height: 2.4 * w.k; radius: height / 2
                color: "#94a3b8"
            }
        }
    }
}
