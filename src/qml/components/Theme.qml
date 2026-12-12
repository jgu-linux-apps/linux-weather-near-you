pragma Singleton
import QtQuick

// Aurora design tokens (same values as design/mockup-0.0.1). `dark` is bound from Main.qml.
QtObject {
    property bool dark: false
    property bool animate: false                 // set by Main: animations on, window visible, system allows
    // one shared animation clock (seconds), advanced by a Timer in Main at a capped frame rate:
    // Qt Quick redraws the whole window per frame, so 12–24 updates/s instead of 60 is most of the saving
    property real t: 0
    property int fps: 12
    property string displayFont: "Ubuntu Sans"   // Outfit when installed/bundled
    property string uiFont: "Ubuntu Sans"

    readonly property color fg: dark ? "#ecebff" : "#1f1a3a"
    readonly property color fg2: dark ? Qt.rgba(0.925, 0.92, 1, 0.70) : Qt.rgba(0.12, 0.10, 0.23, 0.68)
    readonly property color fg3: dark ? Qt.rgba(0.925, 0.92, 1, 0.47) : Qt.rgba(0.12, 0.10, 0.23, 0.48)
    readonly property color glass: dark ? Qt.rgba(1, 1, 1, 0.055) : Qt.rgba(1, 1, 1, 0.56)
    readonly property color glassStrong: dark ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(1, 1, 1, 0.76)
    readonly property color glassLine: dark ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(1, 1, 1, 0.78)
    readonly property color hair: dark ? Qt.rgba(1, 1, 1, 0.07) : Qt.rgba(0.12, 0.10, 0.23, 0.08)
    readonly property color bar: dark ? Qt.rgba(0.04, 0.05, 0.10, 0.40) : Qt.rgba(1, 1, 1, 0.46)
    readonly property color popup: dark ? "#161a2e" : "#fbfaff"
    readonly property color field: dark ? Qt.rgba(1, 1, 1, 0.06) : "#f0edf9"        // inputs on a popup
    readonly property color fieldLine: dark ? Qt.rgba(1, 1, 1, 0.14) : Qt.rgba(0.12, 0.10, 0.23, 0.16)

    readonly property color accent: dark ? "#22d3ee" : "#6d4dff"
    readonly property color gradA: dark ? "#a855f7" : "#7c5cff"
    readonly property color gradB: dark ? "#22d3ee" : "#22b8e6"

    readonly property color temp: dark ? "#fb923c" : "#ff7a45"
    readonly property color feels: dark ? "#fdba74" : "#c2410c"
    readonly property color rain: dark ? "#60a5fa" : "#3b82f6"
    readonly property color snow: dark ? "#c7d7ff" : "#6f7ff0"          // fresh snow (its own colour next to rain)
    readonly property color wind: dark ? "#2dd4bf" : "#0d9488"
    readonly property color cloud: dark ? "#94a3b8" : "#64748b"
    readonly property color good: "#22c55e"
    readonly property color warn: "#f59e0b"
    readonly property color bad: "#ef4444"

    readonly property int radius: 20
    readonly property int windowRadius: 12

    // background gradient for a sky family (sun, clouds, rain, storm, snow, fog, night)
    function sky(name) {
        const light = {
            sun: ["#9fd3ff", "#cfe8ff", "#f7efff", "#fff1e6"], clouds: ["#b8c8e0", "#dfe6f2", "#efeaf7", "#f4f1fa"],
            rain: ["#8fa3c0", "#b7c3d6", "#d7d4e6", "#e4e1ee"], storm: ["#5d6680", "#7e86a0", "#a39fbd", "#b9b3cf"],
            snow: ["#d7e6f7", "#eef3fa", "#f8f5ff", "#fbf9ff"], fog: ["#cfd3dc", "#e2e4ea", "#efedf3", "#f4f2f7"],
            night: ["#3b3a7a", "#6b5fa8", "#c4a8d8", "#e0cbe6"]
        }
        const darkSky = {
            sun: ["#0d1a3a", "#102a4f", "#1b1840", "#151330"], clouds: ["#121a2c", "#1a2236", "#191a2e", "#141526"],
            rain: ["#0b1222", "#121b2e", "#151529", "#111122"], storm: ["#07080f", "#10121f", "#1a1030", "#120b22"],
            snow: ["#141d30", "#1d2840", "#1e1d36", "#18172c"], fog: ["#161a24", "#1d212c", "#1f1e2c", "#191824"],
            night: ["#04050c", "#080b1c", "#0c0e1a", "#0a0b16"]
        }
        const t = dark ? darkSky : light
        return t[name] || t.clouds
    }

    function qualityColor(q) {
        return q === "exact" || q === "precise" ? good : q === "good" ? "#14b8a6" : q === "approx" ? warn
             : q === "poor" ? bad : fg3
    }
}
