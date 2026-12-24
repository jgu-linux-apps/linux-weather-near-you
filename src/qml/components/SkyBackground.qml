import QtQuick
import QtQuick.Effects

// Weather backdrop. It only receives the weather state (`sky`: sun, clouds, rain, storm, snow,
// fog, night) and the shared clock Theme.t; fetching data never rebuilds it, a new state only
// changes which layers show.
//
// Everything soft (glows, clouds, sun rays) is an SVG rasterised once by QtSvg and then only moved
// or faded: smooth on every GPU (vector radial gradients drawn by QtQuick.Shapes came out as hard
// blocks on NVIDIA/OpenGL) and cheap. Positions are plain functions of Theme.t, which Main advances
// 12 or 24 times a second and only while the window can be seen and animations are allowed.
Item {
    id: root
    property string sky: "clouds"
    property real cornerRadius: 0
    // inside a card: the card clips; layers stay away from its rounded corners (no inset strip,
    // no Aurora corner glows — the window behind already has them)
    property bool inCard: false
    readonly property real t: Theme.t
    readonly property var stops: Theme.sky(sky)
    readonly property bool rainy: sky === "rain" || sky === "storm"
    readonly property bool wet: rainy || sky === "snow"
    // rain/snow may fall at all (the hero card: only while it rains or snows now)
    property bool precip: true
    // burst mode (the window backdrop): rain, snow and lightning play for a few seconds after
    // replay() — page load, a new fetch, another sky — then fade out. Timed by the shared clock
    // Theme.t, so it costs no frames of its own and stops with the animations switch.
    property bool burst: false
    property real burstHold: 5.0
    property real burstFade: 1.5
    property real burstStart: -1000
    function replay() { burstStart = Theme.t }
    onSkyChanged: replay()
    readonly property real effects: !precip ? 0
        : !burst ? 1
        : !Theme.animate ? 0
        : Math.max(0, Math.min(1, 1 - (t - burstStart - burstHold) / burstFade))
    // something moves fast enough to want the higher frame rate
    readonly property bool particlesActive: wet && effects > 0
    function phase(period) { return (t / period) % 1 }                     // 0…1 saw-tooth
    function wave(period) { return Math.sin(t / period * 2 * Math.PI) }    // −1…1
    function tex(name) { return System.root + "icons/sky/" + name + ".svg" }

    // ---- sky gradient
    Rectangle {
        anchors.fill: parent
        radius: root.cornerRadius
        gradient: Gradient {
            GradientStop { position: 0.0; color: root.stops[0]; Behavior on color { ColorAnimation { duration: 900 } } }
            GradientStop { position: 0.38; color: root.stops[1]; Behavior on color { ColorAnimation { duration: 900 } } }
            GradientStop { position: 0.72; color: root.stops[2]; Behavior on color { ColorAnimation { duration: 900 } } }
            GradientStop { position: 1.0; color: root.stops[3]; Behavior on color { ColorAnimation { duration: 900 } } }
        }
    }

    // a soft round light: centre (cx, cy), radius rad
    component Glow: Image {
        property string tone: "cyan"
        property real cx
        property real cy
        property real rad
        source: root.tex("glow-" + tone)
        sourceSize: Qt.size(256, 256)
        smooth: true
        x: cx - rad; y: cy - rad; width: 2 * rad; height: 2 * rad
    }
    component Cloud: Image {
        property string tone: "white"
        source: root.tex("cloud-" + tone)
        sourceSize: Qt.size(512, 256)
        smooth: true
    }

    // the window's rounded corners: the layers fill the whole window and are cut to the rounded
    // shape by a mask (only while the window has rounded corners; maximized/full screen draws
    // directly). Before 0.0.9 the layers stopped 12 px above and below the edges instead, which
    // showed as a darker band under the title bar and above the footer.
    Rectangle {
        id: cornerMask
        anchors.fill: parent
        radius: root.cornerRadius
        visible: false
        layer.enabled: stage.layer.enabled
        layer.smooth: true
    }
    Item {
        id: stage
        anchors.fill: parent
        clip: true
        layer.enabled: !root.inCard && root.cornerRadius > 0
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: cornerMask
            maskThresholdMin: 0.5
            maskSpreadAtMin: 1.0
        }
        readonly property real sunX: width * (root.inCard ? 0.78 : 0.82)
        readonly property real sunY: height * (root.inCard ? 0.22 : 0.06)
        readonly property real cloudShift: root.inCard ? 0.12 : 0       // keep clouds off the top corners

        // Aurora signature (dark): cyan from the top-left, violet from the bottom-right
        Glow { visible: Theme.dark && !root.inCard; tone: "cyan"; opacity: 0.22; cx: stage.width * 0.12; cy: -stage.height * 0.05; rad: stage.width * 0.55 }
        Glow { visible: Theme.dark && !root.inCard; tone: "violet"; opacity: 0.26; cx: stage.width; cy: stage.height * 1.05; rad: stage.width * 0.5 }

        // ---- sun: warm glow that breathes, rays turning slowly
        Item {
            visible: root.sky === "sun"
            anchors.fill: parent
            Glow {
                tone: "sun"; cx: stage.sunX; cy: stage.sunY; rad: stage.width * 0.34
                opacity: (Theme.dark ? 0.45 : 0.9) * (0.88 + 0.12 * root.wave(10))
            }
            Image {
                readonly property real r: stage.width * 0.5
                source: root.tex("rays"); sourceSize: Qt.size(512, 512); smooth: true
                x: stage.sunX - r; y: stage.sunY - r; width: 2 * r; height: 2 * r
                opacity: Theme.dark ? 0.3 : 0.75
                rotation: root.phase(120) * 360
            }
        }

        // ---- clouds: two strips (far = slower, smaller, fainter; near = faster), each twice the
        // window width with two identical halves → seamless loop
        component CloudStrip: Item {
            id: cs
            property var blobs: []               // [x (0…1 of width), y (0…1 of height), width (0…1)]
            property real period: 120            // seconds to cross the window once
            property string tone: "white"
            width: stage.width * 2; height: stage.height
            x: -root.phase(period) * stage.width
            Repeater {
                model: cs.blobs.length * 2
                delegate: Cloud {
                    required property int index
                    readonly property var b: cs.blobs[index % cs.blobs.length]
                    tone: cs.tone
                    x: (b[0] + (index >= cs.blobs.length ? 1 : 0)) * stage.width
                    y: (b[1] + stage.cloudShift) * stage.height
                    width: b[2] * stage.width; height: width / 2
                }
            }
        }
        Item {
            visible: root.sky !== "fog" && root.sky !== "night"
            anchors.fill: parent
            readonly property string tone: root.sky === "storm" ? "dark" : root.rainy ? "grey" : "white"
            readonly property real strength: Theme.dark ? (root.sky === "storm" ? 0.7 : root.rainy ? 0.22 : 0.14)
                                                        : (root.sky === "sun" ? 0.55 : root.rainy ? 0.8 : 0.7)
            CloudStrip {
                tone: parent.tone
                opacity: parent.strength * 0.7
                period: root.rainy ? 140 : 200
                blobs: root.sky === "sun" ? [[0.55, 0.20, 0.22]]
                     : [[0.05, 0.16, 0.30], [0.38, 0.22, 0.26], [0.70, 0.12, 0.32]]
            }
            CloudStrip {
                tone: parent.tone
                opacity: parent.strength
                period: root.rainy ? 80 : 110
                blobs: root.sky === "sun" ? [[0.08, 0.05, 0.28], [0.42, 0.18, 0.20]]
                     : [[0.00, -0.04, 0.44], [0.30, 0.04, 0.36], [0.58, -0.06, 0.46], [0.84, 0.06, 0.34]]
            }
        }

        // ---- falling tiles (rain, snow): one textured quad moved by the clock
        component TileFall: Image {
            property int tile: 192
            property real period: 0.6          // seconds per tile height
            property real drift: 0             // px sideways per tile
            readonly property real p: root.phase(period)
            fillMode: Image.Tile
            sourceSize: Qt.size(tile, tile)
            width: stage.width + 2 * tile; height: stage.height + 2 * tile
            x: -tile + p * drift
            y: -tile + p * tile
        }
        Item {
            objectName: "rainLayer"
            visible: root.rainy && root.effects > 0
            anchors.fill: parent
            rotation: 12
            scale: 1.08
            // the window's short burst must be seen; the hero card's steady rain stays subtle
            opacity: (root.burst ? (Theme.dark ? 0.95 : 1.0) : (Theme.dark ? 0.42 : 0.6)) * root.effects
            TileFall { source: root.tex("rain"); period: 0.52 }
            TileFall { source: root.tex("rain"); tile: 128; period: 0.8; opacity: 0.6 }
        }
        Item {
            objectName: "snowLayer"
            visible: root.sky === "snow" && root.effects > 0
            anchors.fill: parent
            opacity: (root.burst ? 1.0 : (Theme.dark ? 0.7 : 0.9)) * root.effects
            TileFall { source: root.tex("snow-far" + (Theme.dark ? "" : "-light")); period: 16; drift: 40; opacity: 0.7 }
            TileFall { source: root.tex("snow-near" + (Theme.dark ? "" : "-light")); tile: 256; period: 11; drift: -60 }
        }

        // ---- night: two sparse star fields twinkling gently out of phase (few and dim: text must
        // stay readable over them), the moon, aurora ribbons drifting
        Item {
            visible: root.sky === "night"
            anchors.fill: parent
            Item {
                objectName: "stars"
                anchors.fill: parent
                opacity: root.inCard ? 0.6 : 1
                Image {
                    anchors.fill: parent; fillMode: Image.Tile; sourceSize: Qt.size(256, 256)
                    source: root.tex("stars-a")
                    opacity: (Theme.dark ? 0.42 : 0.32) + 0.1 * root.wave(8.4)
                }
                Image {
                    anchors.fill: parent; fillMode: Image.Tile; sourceSize: Qt.size(256, 256)
                    source: root.tex("stars-b")
                    opacity: 0.34 - 0.1 * root.wave(10.6)
                }
            }
            Item {
                width: stage.width; height: stage.height
                x: 60 * root.wave(40)
                Glow { tone: "green"; opacity: Theme.dark ? 0.24 : 0.32; cx: stage.width * 0.30; cy: stage.height * 0.10; rad: stage.width * 0.42 }
                Glow { tone: "violet"; opacity: Theme.dark ? 0.20 : 0.24; cx: stage.width * 0.58; cy: stage.height * 0.02; rad: stage.width * 0.34 }
            }
            // the window's moon; the hero card leaves it out (its weather icon already shows the moon)
            Glow { visible: !root.inCard; tone: "moon"; opacity: 0.35; cx: stage.width * 0.66; cy: stage.height * 0.05; rad: 130 }
            Rectangle {
                visible: !root.inCard
                x: stage.width * 0.66 - 22; y: stage.height * 0.05 - 22; width: 44; height: 44; radius: 22
                gradient: Gradient { GradientStop { position: 0; color: "#fffaf0" } GradientStop { position: 1; color: "#f3e7c9" } }
            }
        }

        // ---- fog: a haze that thickens towards the ground and three banks drifting over it at
        // different speeds. The banks are noise pictures (tools/build_fog_textures.py) with no
        // outline of their own; two copies side by side make each loop seamless. In a card the banks
        // fade out before its top and bottom edge, because the card clips square, not rounded.
        component FogBank: Item {
            id: fb
            objectName: "fogBank"
            property string tone: "far"
            property real span: 1.4              // width of one copy, in stage widths (at least 1)
            property real period: 120            // seconds to drift by one copy
            property real start: 0               // where in the loop it begins
            property real rise: 0                // slow up-and-down movement, in stage heights
            property real from: 0
            property real tall: 1
            width: stage.width * span; height: stage.height * tall
            x: -((root.t / period + start) % 1) * width
            y: stage.height * (from + rise * root.wave(period * 0.4))
            Repeater {
                model: 2
                delegate: Image {
                    required property int index
                    objectName: "fogCopy"
                    x: index * fb.width; width: fb.width; height: fb.height
                    source: System.root + "icons/sky/fog-" + fb.tone + ".png"
                    smooth: true
                }
            }
        }
        Item {
            objectName: "fogLayer"
            visible: root.sky === "fog"
            anchors.fill: parent
            // white fog behind white text: keep it thin in the dark theme
            opacity: Theme.dark ? 0.25 : 0.95
            Rectangle {
                anchors.fill: parent
                radius: root.inCard ? root.cornerRadius : 0
                gradient: Gradient {
                    GradientStop { position: 0.25; color: Qt.rgba(0.93, 0.95, 0.98, 0) }
                    GradientStop { position: 1.0; color: Qt.rgba(0.93, 0.95, 0.98, 0.35) }
                }
            }
            FogBank { tone: "far"; span: 1.3; period: 210; from: root.inCard ? 0.02 : -0.12; tall: 0.75; rise: 0.015; opacity: 0.6 }
            FogBank { tone: "far"; span: 1.9; period: 170; start: 0.45; from: root.inCard ? 0.16 : 0.18; tall: 0.8; rise: 0.02; opacity: 0.7 }
            FogBank { tone: "near"; span: 1.6; period: 100; start: 0.2; from: root.inCard ? 0.14 : 0.30; tall: 0.85; rise: 0.015; opacity: 0.9 }
        }

        // ---- storm: a rare double flash, every ~18 s (from the clock, no timers of its own)
        Rectangle {
            visible: root.sky === "storm" && root.effects > 0
            anchors.fill: parent
            color: Theme.dark ? "#c4b5fd" : "white"
            readonly property real s: root.burst ? root.t - root.burstStart + 5.5 : (root.t % 18)   // burst: one double flash 1.5 s in
            opacity: root.effects * (s > 7.0 && s < 7.12 ? 0.42 : s > 7.3 && s < 7.38 ? 0.25 : s > 15.0 && s < 15.15 ? 0.35 : 0)
        }
    }
}
