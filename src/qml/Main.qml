import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "components"
import "views"

ApplicationWindow {
    id: win
    readonly property var ws: App.windowState()
    width: ws.width
    height: ws.height
    minimumWidth: 980
    minimumHeight: 640
    visible: true
    title: tr("app.title")
    flags: Qt.Window | Qt.FramelessWindowHint
    color: "transparent"
    font.family: Theme.uiFont

    property string page: "now"
    onPageChanged: {
        if (page === "storm") mapView.mapLayer = "storm"
        else if (page === "map" && mapView.mapLayer === "storm") mapView.mapLayer = "precip"
    }
    property string devDialog: ""      // --dialog (development screenshots)
    property string devSky: ""         // --sky: show another backdrop (development screenshots, data unchanged)
    // animations run only when allowed in the app and the system, and the window can be seen
    // (a focused window is on screen even if Wayland's frame-callback heuristics say otherwise)
    readonly property bool animating: App.animations && System.animations && (System.exposed || active)
                                      && visibility !== Window.Minimized && visibility !== Window.Hidden
    readonly property bool isDark: Theme.dark
    onDevDialogChanged: {
        if (devDialog === "location") locDialog.open()
        else if (devDialog === "moon") moonDialog.open()
        else if (devDialog === "consent") consentDialog.open()
        else if (devDialog === "loccard") titleBar.openLocationCard()
        else if (devDialog === "menu") titleBar.openMenu()
        else if (devDialog) { settingsDialog.about = devDialog === "about"; settingsDialog.open() }
    }
    readonly property bool rounded: visibility !== Window.Maximized && visibility !== Window.FullScreen
    property size normalSize: Qt.size(ws.width, ws.height)
    function tr(k) { return App.lang, App.t(k) }
    function toggleMaximized() { visibility === Window.Maximized ? showNormal() : showMaximized() }
    function toggleFullScreen() { visibility === Window.FullScreen ? showNormal() : showFullScreen() }

    Binding { target: Theme; property: "dark"; value: App.theme === "dark" || (App.theme === "system" && System.dark) }
    Binding { target: Theme; property: "animate"; value: win.animating }
    readonly property string skyNow: win.devSky || (App.view.current && App.view.current.sky) || "clouds"
    readonly property var curNow: App.view.current || ({})
    readonly property string heroSky: win.devSky || win.curNow.sky || "clouds"
    // --sky shows its rain/snow in the hero too; otherwise only while it rains or snows now
    readonly property bool heroPrecip: win.devSky !== "" || !!win.curNow.precipNow
    readonly property bool heroWet: win.heroPrecip && (win.heroSky === "rain" || win.heroSky === "storm" || win.heroSky === "snow")
    // 24 frames/s only while something falls (the window's short burst, or rain/snow in the hero)
    // and only while you work in this window
    Binding { target: Theme; property: "fps"
              value: win.active && (backdrop.particlesActive || win.heroWet) ? 24 : 12 }
    // a new forecast replays the window's short weather effects
    readonly property var fetchedAt: win.curNow.time || ""
    onFetchedAtChanged: backdrop.replay()
    // …and so does showing the window again (from the tray, after minimizing)
    onAnimatingChanged: if (animating) backdrop.replay()
    Timer {                       // the animation clock: stops with `animating`, so a hidden window costs nothing
        interval: Math.round(1000 / Theme.fps)
        repeat: true
        running: win.animating
        onTriggered: Theme.t += interval / 1000
    }
    Component.onCompleted: {
        if (System.fonts.indexOf("Outfit") >= 0) Theme.displayFont = "Outfit"
        if (System.fonts.indexOf("Ubuntu Sans") < 0) Theme.uiFont = "Ubuntu"
        if (ws.maximized) showMaximized()
    }
    onWidthChanged: if (rounded) normalSize = Qt.size(width, height)
    onHeightChanged: if (rounded) normalSize = Qt.size(width, height)
    onClosing: (close) => {
        App.saveWindowState(normalSize.width, normalSize.height, visibility === Window.Maximized)
        if (App.closeToTray) {
            close.accepted = false
            if (System.trayAvailable()) win.hide()           // keeps running in the top bar
            else trayMissing.open()                          // never vanish without a way back
            return
        }
        Qt.quit()
    }

    Shortcut { sequences: [StandardKey.Refresh, "Ctrl+R"]; onActivated: App.refreshNow() }
    Shortcut { sequence: "F11"; onActivated: win.toggleFullScreen() }
    Shortcut { sequence: "Ctrl+L"; onActivated: locDialog.open() }
    Shortcut { sequence: "Ctrl+1"; onActivated: win.page = "now" }
    Shortcut { sequence: "Ctrl+2"; onActivated: win.page = "h48" }
    Shortcut { sequence: "Ctrl+3"; onActivated: win.page = "d14" }
    Shortcut { sequence: "Ctrl+4"; onActivated: win.page = "map" }
    Shortcut { sequence: "Ctrl+5"; onActivated: win.page = "storm" }
    Shortcut { sequences: [StandardKey.Quit]; onActivated: Qt.quit() }

    // ---- rounded frame: the backdrop, title bar and footer round their own corners (no extra
    // render pass over the whole window); the content stays inside the margins
    Item {
        id: frame
        anchors.fill: parent

        SkyBackground {
            id: backdrop
            anchors.fill: parent
            cornerRadius: win.rounded ? Theme.windowRadius : 0
            objectName: "sky"
            sky: win.skyNow
            burst: true                 // rain/snow/lightning over the whole window: a few seconds only
            Component.onCompleted: replay()
        }

        TitleBar {
            id: titleBar
            anchors { left: parent.left; right: parent.right; top: parent.top }
            window: win
            page: win.page
            onPageRequested: (p) => win.page = p
            onLocationClicked: locDialog.open()
            onSettingsClicked: { settingsDialog.about = false; settingsDialog.open() }
            onAboutClicked: { settingsDialog.about = true; settingsDialog.open() }
        }

        ColumnLayout {
            anchors { left: parent.left; right: parent.right; top: titleBar.bottom; bottom: footer.top
                      leftMargin: 20; rightMargin: 20; topMargin: 16; bottomMargin: 14 }
            spacing: 12

            Banner {                       // a new release on GitHub (weathernear/updates.py)
                id: updBanner
                objectName: "updateBanner"
                Layout.fillWidth: true
                readonly property var u: App.updates
                readonly property string st: u.state
                readonly property string v: u.version
                visible: ["available", "downloading", "installing", "installed", "latest", "error"].indexOf(st) >= 0
                severity: st === "error" ? "error" : "info"
                title: st === "available" ? App.tf("upd.avail.title", v)
                     : st === "downloading" ? App.tf("upd.downloading", v) + " " + Math.round(u.progress * 100) + "%"
                     : st === "installing" ? App.tf("upd.installing", v)
                     : st === "installed" ? App.tf("upd.installed", v)
                     : st === "latest" ? App.tf("upd.latest", u.current)
                     : st === "error" ? u.error : ""
                body: st === "available" ? win.tr("upd.avail.body")
                    : st === "installing" ? win.tr("upd.installing.body")
                    : st === "installed" ? win.tr("upd.installed.body") : ""
                actionText: st === "available" ? win.tr("upd.install")
                          : st === "installed" ? win.tr("upd.restart")
                          : st === "latest" ? win.tr("upd.ok")
                          : st === "error" ? win.tr("upd.retry") : ""
                secondText: ["available", "installed", "error"].indexOf(st) >= 0 ? win.tr("upd.later") : ""
                onAction: st === "available" ? u.install()
                        : st === "installed" ? u.restart()
                        : st === "error" ? (u.hasUpdate ? u.install() : u.checkNow())
                        : u.dismiss()
                onSecond: u.dismiss()
            }

            // location problems first: they decide what the forecast is for
            Banner {
                Layout.fillWidth: true
                visible: App.location.low === true
                severity: "warning"
                title: App.location.lowTitle || ""
                body: App.location.lowBody || ""
                actionText: App.location.confirmText || win.tr("loc.pick")
                secondText: App.location.confirmText ? win.tr("loc.other") : ""
                onAction: App.location.confirmText ? App.confirmNearbyPlace() : locDialog.open()
                onSecond: locDialog.open()
            }
            Banner {
                Layout.fillWidth: true
                visible: (App.location.error || "").length > 0 && !App.location.known
                // "not asked yet" / "turned off" is the person's choice, not a failure
                severity: noConsent ? "info" : App.location.known ? "warning" : "error"
                title: App.location.error || ""
                body: (App.location.isLast ? win.tr("loc.last") + ": " + (App.location.coords || "") + ". " : "") + win.tr("loc.err.hint")
                readonly property bool noConsent: App.location.errorKind === "consent" || App.location.errorKind === "off"
                actionText: win.tr("loc.pick")
                secondText: noConsent ? win.tr("consent.enable") : App.location.errorKind === "disabled" ? "" : win.tr("loc.refresh")
                onAction: locDialog.open()
                onSecond: noConsent ? consentDialog.open() : App.relocate()
            }
            Banner {                       // severe weather in the next hours (forecast based)
                Layout.fillWidth: true
                readonly property var al: (App.view.alerts || [])
                visible: al.length > 0
                severity: "warning"
                title: al.length ? al.map(a => a.title).join(" · ") : ""
                body: al.length ? al[0].body : ""
                actionText: al.length && al[0].kind === "storm" ? win.tr("nav.storm") : ""
                onAction: win.page = "storm"
            }
            Banner {
                Layout.fillWidth: true
                readonly property var st: App.view.status || ({})
                visible: (st.text || "").length > 0 && st.kind !== "loading"
                severity: st.severity || "info"
                body: st.text || ""
                actionText: st.kind === "stale" ? "" : win.tr("st.retry")
                onAction: App.refreshNow()
            }

            // content
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                // empty state: no place yet, or first download running
                ColumnLayout {
                    anchors.centerIn: parent
                    visible: !App.view.hasData
                    spacing: 14
                    BusyIndicator { running: parent.visible && (App.busy || !App.location.known && App.location.mode === "auto" && !App.location.error)
                                    Layout.alignment: Qt.AlignHCenter }
                    Text {
                        text: App.location.known ? ((App.view.status && App.view.status.text) || win.tr("st.loading"))
                                                 : (App.location.title || "")
                        color: Theme.fg2
                        font.family: Theme.displayFont; font.pixelSize: 18
                        horizontalAlignment: Text.AlignHCenter
                        Layout.maximumWidth: 520; wrapMode: Text.WordWrap
                    }
                    RowLayout {
                        visible: !App.location.known
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 10
                        AuroraButton {
                            visible: App.location.mode === "auto" && App.locationConsent !== "yes"
                            text: win.tr("consent.allow")
                            onClicked: consentDialog.open()
                        }
                        AuroraButton {
                            primary: true
                            text: win.tr("loc.pick")
                            onClicked: locDialog.open()
                        }
                    }
                }

                NowView {
                    anchors.fill: parent
                    heroSky: win.heroSky
                    heroPrecip: win.heroPrecip
                    onDayClicked: (i) => { daysView.sel = i; win.page = "d14" }
                    onOpenMap: (layer) => { mapView.mapLayer = layer; win.page = "map" }
                    onOpenMoon: moonDialog.open()
                    visible: App.view.hasData === true
                    opacity: win.page === "now" ? 1 : 0
                    enabled: win.page === "now"
                    Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                }
                HoursView {
                    anchors.fill: parent
                    visible: App.view.hasData === true && opacity > 0
                    opacity: win.page === "h48" ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                }
                MapView {
                    id: mapView
                    objectName: "mapView"
                    anchors.fill: parent
                    visible: App.view.hasData === true && opacity > 0
                    opacity: win.page === "map" || win.page === "storm" ? 1 : 0
                    // "Storms" is the map on its storm layer; picking another layer there means the map tab
                    onMapLayerChanged: {
                        if (mapLayer !== "storm" && win.page === "storm") win.page = "map"
                        else if (mapLayer === "storm" && win.page === "map") win.page = "storm"
                    }
                    Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                }
                DaysView {
                    id: daysView
                    anchors.fill: parent
                    visible: App.view.hasData === true && opacity > 0
                    opacity: win.page === "d14" ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                }
            }
        }

        Footer { id: footer; window: win; anchors { left: parent.left; right: parent.right; bottom: parent.bottom } }
    }

    Rectangle {          // hairline window border (no compositor shadow for frameless windows)
        anchors.fill: parent
        visible: win.rounded
        radius: Theme.windowRadius
        color: "transparent"
        border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(0.2, 0.15, 0.45, 0.18)
    }

    // ---- resize handles (frameless window)
    component Edge: MouseArea {
        property int edges
        hoverEnabled: true
        enabled: win.rounded
        acceptedButtons: Qt.LeftButton
        onPressed: win.startSystemResize(edges)
    }
    Edge { edges: Qt.LeftEdge; cursorShape: Qt.SizeHorCursor; width: 6; anchors { left: parent.left; top: parent.top; bottom: parent.bottom; topMargin: 12; bottomMargin: 12 } }
    Edge { edges: Qt.RightEdge; cursorShape: Qt.SizeHorCursor; width: 6; anchors { right: parent.right; top: parent.top; bottom: parent.bottom; topMargin: 12; bottomMargin: 12 } }
    Edge { edges: Qt.TopEdge; cursorShape: Qt.SizeVerCursor; height: 5; anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 12; rightMargin: 12 } }
    Edge { edges: Qt.BottomEdge; cursorShape: Qt.SizeVerCursor; height: 6; anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 12; rightMargin: 12 } }
    Edge { edges: Qt.LeftEdge | Qt.TopEdge; cursorShape: Qt.SizeFDiagCursor; width: 12; height: 12; anchors { left: parent.left; top: parent.top } }
    Edge { edges: Qt.RightEdge | Qt.TopEdge; cursorShape: Qt.SizeBDiagCursor; width: 12; height: 12; anchors { right: parent.right; top: parent.top } }
    Edge { edges: Qt.LeftEdge | Qt.BottomEdge; cursorShape: Qt.SizeBDiagCursor; width: 12; height: 12; anchors { left: parent.left; bottom: parent.bottom } }
    Edge { edges: Qt.RightEdge | Qt.BottomEdge; cursorShape: Qt.SizeFDiagCursor; width: 12; height: 12; anchors { right: parent.right; bottom: parent.bottom } }

    Popup {
        id: trayMissing
        objectName: "trayMissing"
        parent: Overlay.overlay
        modal: true
        width: Math.min(480, win.width - 40)
        x: (win.width - width) / 2; y: 90
        padding: 20
        background: Rectangle { radius: 18; color: Theme.popup; border.color: Theme.glassLine }
        Overlay.modal: Rectangle { color: Qt.rgba(0.05, 0.05, 0.12, 0.35) }
        contentItem: ColumnLayout {
            spacing: 12
            Text { text: win.tr("tray.missing.title"); color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 19 }
            Text { text: win.tr("tray.missing.body"); color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 13
                   wrapMode: Text.WordWrap; Layout.fillWidth: true }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 8
                AuroraButton { text: win.tr("tray.missing.keep"); onClicked: trayMissing.close() }
                AuroraButton { text: win.tr("tray.missing.quit"); primary: true; onClicked: Qt.quit() }
            }
        }
    }
    LocationDialog { id: locDialog; parent: Overlay.overlay }
    SettingsDialog { id: settingsDialog; parent: Overlay.overlay }
    MoonDialog { id: moonDialog; parent: Overlay.overlay }
    ConsentDialog { id: consentDialog; parent: Overlay.overlay; onPickPlace: locDialog.open() }
    // "use your location?": on a first start, and when "My location" is picked after a no
    Connections { target: App; function onConsentRequested() { consentDialog.open() } }
    Timer {
        interval: 400; running: true
        onTriggered: if (App.locationConsent === "ask" && App.location.mode === "auto" && !win.devDialog) consentDialog.open()
    }
}
