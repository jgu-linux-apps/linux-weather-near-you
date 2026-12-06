import QtQuick
import QtQuick.Shapes

// Line icons drawn as vector paths (24×24 grid), coloured from the theme.
Item {
    id: root
    property string name: ""
    property color color: Theme.fg2
    property real lineWidth: 2
    implicitWidth: 18
    implicitHeight: 18

    readonly property var paths: ({
        refresh: "M21 12a9 9 0 1 1-3-6.7L21 8 M21 3v5h-5",
        menu: "M4 6h16 M4 12h16 M4 18h16",
        pin: "M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12z M14.5 10a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0",
        chevron: "M6 9l6 6 6-6",
        close: "M6 6l12 12 M18 6L6 18",
        min: "M6 12h12",
        max: "M6 6h12v12H6z",
        restore: "M8 9h9v9H8z M7 15H6V6h9v1",
        search: "M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14z M16 16l5 5",
        gps: "M12 2v3 M12 19v3 M2 12h3 M19 12h3 M12 19a7 7 0 1 1 0-14 7 7 0 0 1 0 14z M12 14a2 2 0 1 1 0-4 2 2 0 0 1 0 4z",
        plus: "M12 5v14 M5 12h14",
        trash: "M4 7h16 M9 7V4h6v3 M6 7l1 13h10l1-13",
        check: "M5 12l5 5 9-10",
        warn: "M12 3l10 18H2z M12 10v5 M12 18v.5",
        info: "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18z M12 11v6 M12 7.5v.5",
        sliders: "M4 7h10 M18 7h2 M4 17h4 M12 17h8 M16 5v4 M10 15v4",
        drop: "M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z",
        map: "M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z M9 3v15 M15 6v15",
        arrow: "M12 3l6 16-6-4-6 4z",
        bolt: "M13 2L4.5 13.5H11L10 22l8.5-11.5H12z",
        dock: "M4 15h16v5H4z M8 4h8v8H8z",
        fullscreen: "M4 9V4h5 M15 4h5v5 M20 15v5h-5 M9 20H4v-5",
        download: "M12 4v11 M7 10l5 5 5-5 M5 20h14",
        power: "M12 3v8 M6.6 6.6a8 8 0 1 0 10.8 0",
        offline: "M3 3l18 18 M8.5 16.5a5 5 0 0 1 7 0 M5 12.5a10 10 0 0 1 4-2.4 M19 12.5a10 10 0 0 0-3-2 M2 8.8a15 15 0 0 1 4.2-2.6 M22 8.8A15 15 0 0 0 11 5 M12 20h.01"
    })

    Shape {
        width: 24; height: 24
        preferredRendererType: Shape.CurveRenderer
        transform: Scale { xScale: root.width / 24; yScale: root.height / 24 }
        ShapePath {
            strokeColor: root.color
            strokeWidth: root.lineWidth
            fillColor: root.name === "arrow" ? root.color : "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: root.paths[root.name] || "" }
        }
    }
}
