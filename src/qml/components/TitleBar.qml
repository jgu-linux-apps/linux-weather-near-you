import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

// Aurora title bar: app id, location pill, view switcher, refresh state, menu, window buttons.
// The empty area drags the window (startSystemMove works on Wayland), double click maximizes.
Rectangle {
    id: bar
    property var window
    property string page: "now"
    signal pageRequested(string page)
    signal locationClicked()
    signal settingsClicked()
    signal aboutClicked()

    height: 52
    color: Theme.bar
    topLeftRadius: window && window.rounded ? Theme.windowRadius : 0
    topRightRadius: topLeftRadius
    Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 1; color: Theme.glassLine }

    function tr(k) { return App.lang, App.t(k) }
    function openLocationCard() { locCard.open() }
    function openMenu() { menu.open() }

    DragHandler {
        target: null
        grabPermissions: PointerHandler.CanTakeOverFromAnything
        onActiveChanged: if (active) bar.window.startSystemMove()
    }
    TapHandler {
        acceptedButtons: Qt.LeftButton
        onDoubleTapped: bar.window.toggleMaximized()
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 14
        anchors.rightMargin: 10
        spacing: 12

        Image {
            source: System.root + "icons/hicolor/scalable/apps/linux-weather-near-you-" + (Theme.dark ? "dark" : "light") + ".svg"
            sourceSize: Qt.size(52, 52)
            Layout.preferredWidth: 26; Layout.preferredHeight: 26
        }
        Text {
            text: bar.tr("app.title")
            color: Theme.fg
            font.family: Theme.displayFont
            font.pixelSize: 15
            font.weight: Font.DemiBold
            visible: bar.width > 1060
        }

        // location: a compact pin with the place name; details in a card on click
        AbstractButton {
            id: pill
            Layout.maximumWidth: 240
            implicitWidth: pillRow.implicitWidth + 22
            implicitHeight: 32
            hoverEnabled: true
            onClicked: locCard.opened ? locCard.close() : locCard.open()
            Accessible.name: App.location.title || ""
            background: Rectangle {
                radius: 16
                color: pill.hovered || locCard.opened ? Theme.glassStrong : Theme.glass
                border.color: Theme.glassLine
            }
            contentItem: RowLayout {
                id: pillRow
                spacing: 7
                Item {
                    implicitWidth: 18; implicitHeight: 18
                    UiIcon { anchors.fill: parent; name: "pin"; color: Theme.accent; lineWidth: 2.2 }
                    Rectangle {          // quality dot on the pin
                        width: 8; height: 8; radius: 4; x: 12; y: 0
                        border.color: Theme.dark ? "#161a2e" : "white"; border.width: 1.5
                        color: App.location.known ? Theme.qualityColor(App.location.quality) : Theme.fg3
                        SequentialAnimation on opacity {
                            running: Theme.animate && App.location.mode === "auto" && !App.location.known
                            loops: Animation.Infinite
                            NumberAnimation { to: 0.3; duration: 700 }
                            NumberAnimation { to: 1; duration: 700 }
                        }
                    }
                }
                Text {
                    text: App.location.known ? (App.location.name || App.location.title || "") : (App.location.title || "")
                    color: Theme.fg
                    font.family: Theme.uiFont
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                    Layout.maximumWidth: 180
                }
                UiIcon { name: "chevron"; width: 11; height: 11; color: Theme.fg3; rotation: locCard.opened ? 180 : 0 }
            }

            Popup {
                id: locCard
                y: pill.height + 8
                x: 0
                width: 380
                padding: 16
                background: Rectangle { radius: 16; color: Theme.popup; border.color: Theme.glassLine }
                contentItem: ColumnLayout {
                    spacing: 8
                    RowLayout {
                        spacing: 10
                        UiIcon { name: "pin"; width: 22; height: 22; color: Theme.accent }
                        Text {
                            text: App.location.title || ""
                            color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 19; font.weight: Font.Medium
                            elide: Text.ElideRight; Layout.fillWidth: true
                        }
                    }
                    Text {
                        visible: (App.location.coords || "").length > 0
                        text: App.location.coords || ""
                        color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 13
                        font.features: { "tnum": 1 }
                    }
                    RowLayout {
                        visible: App.location.known === true
                        spacing: 6
                        Rectangle { width: 9; height: 9; radius: 4.5; color: Theme.qualityColor(App.location.quality) }
                        Text {
                            text: (App.location.subtitle || "").split(" · ").slice(1).join(" · ")
                            color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 12
                            wrapMode: Text.WordWrap; Layout.fillWidth: true
                        }
                    }
                    Text {
                        visible: (App.location.source || "").length > 0
                        text: App.location.source || ""
                        color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 12
                        wrapMode: Text.WordWrap; Layout.fillWidth: true
                    }
                    Rectangle {
                        visible: (App.location.note || "").length > 0
                        Layout.fillWidth: true
                        implicitHeight: noteText.implicitHeight + 14
                        radius: 10
                        color: Qt.rgba(Theme.warn.r, Theme.warn.g, Theme.warn.b, 0.14)
                        Text {
                            id: noteText
                            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 10 }
                            text: App.location.note || ""
                            color: Theme.fg; font.family: Theme.uiFont; font.pixelSize: 12; wrapMode: Text.WordWrap
                        }
                    }
                    Flow {
                        Layout.fillWidth: true
                        Layout.topMargin: 4
                        spacing: 8
                        AuroraButton {
                            visible: (App.location.confirmText || "").length > 0
                            primary: true
                            text: App.location.confirmText || ""
                            onClicked: { App.confirmNearbyPlace(); locCard.close() }
                        }
                        AuroraButton { text: bar.tr("loc.pick"); onClicked: { locCard.close(); bar.locationClicked() } }
                        AuroraButton {
                            visible: App.location.mode === "auto"
                            text: bar.tr("loc.refresh"); onClicked: { App.relocate(); locCard.close() }
                        }
                    }
                }
            }
        }

        Item { Layout.fillWidth: true }

        // view switcher
        Rectangle {
            radius: 12
            color: Theme.glass
            border.color: Theme.glassLine
            implicitWidth: seg.implicitWidth + 6
            implicitHeight: 34
            Row {
                id: seg
                anchors.centerIn: parent
                spacing: 2
                Repeater {
                    model: [["now", "nav.now"], ["h48", "nav.h48"], ["d14", "nav.d14"], ["map", "nav.map"], ["storm", "nav.storm"]]
                    delegate: AbstractButton {
                        id: segBtn
                        required property var modelData
                        readonly property bool on: bar.page === modelData[0]
                        implicitWidth: segText.implicitWidth + 30
                        implicitHeight: 28
                        hoverEnabled: true
                        onClicked: bar.pageRequested(modelData[0])
                        background: Rectangle {
                            radius: 9
                            color: segBtn.on && !Theme.dark ? Theme.glassStrong : "transparent"
                            gradient: segBtn.on && Theme.dark ? segGrad : null
                            Gradient {
                                id: segGrad
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: Qt.rgba(0.66, 0.33, 0.97, 0.55) }
                                GradientStop { position: 1; color: Qt.rgba(0.13, 0.83, 0.93, 0.42) }
                            }
                        }
                        contentItem: Text {
                            id: segText
                            text: bar.tr(segBtn.modelData[1])
                            color: segBtn.on ? (Theme.dark ? "white" : Theme.fg) : Theme.fg2
                            font.family: Theme.uiFont
                            font.pixelSize: 13
                            font.weight: segBtn.on ? Font.DemiBold : Font.Medium
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }
            }
        }

        Item { Layout.fillWidth: true }

        Text {
            text: App.busy ? bar.tr("sync.updating")
                 : App.view.meta ? App.tf("sync.updated", App.view.meta.fetched) : bar.tr("sync.never")
            color: Theme.fg3
            font.family: Theme.uiFont
            font.pixelSize: 12
            visible: bar.width > 980
        }
        IconButton {
            glyph: "refresh"
            tip: bar.tr("action.refresh")
            onClicked: App.refreshNow()
            RotationAnimator on rotation { from: 0; to: 360; duration: 900; loops: Animation.Infinite; running: App.busy && Theme.animate }
        }
        IconButton {
            id: menuBtn
            glyph: "menu"
            tip: bar.tr("action.menu")
            onClicked: menu.open()
            AuroraMenu {
                id: menu
                objectName: "mainMenu"
                x: menuBtn.width - width
                y: menuBtn.height + 6
                AuroraMenuItem { glyph: "pin"; text: bar.tr("loc.pick"); onTriggered: bar.locationClicked() }
                AuroraMenuItem { glyph: "gps"; text: bar.tr("loc.refresh"); onTriggered: App.relocate() }
                AuroraMenuSeparator {}
                AuroraMenuItem { glyph: "sliders"; text: bar.tr("action.settings"); onTriggered: bar.settingsClicked() }
                AuroraMenuItem {
                    glyph: "fullscreen"
                    text: bar.tr("action.fullscreen")
                    checkable: true
                    checked: bar.window.visibility === Window.FullScreen
                    onTriggered: bar.window.toggleFullScreen()
                }
                AuroraMenuItem {
                    objectName: "updateMenuItem"
                    glyph: "download"
                    text: App.updates.installed ? bar.tr("upd.restart")
                        : App.updates.hasUpdate ? App.tf("upd.menu.install", App.updates.version)
                        : bar.tr("upd.menu.check")
                    enabled: ["checking", "downloading", "installing"].indexOf(App.updates.state) < 0
                    onTriggered: App.updates.installed ? App.updates.restart()
                               : App.updates.hasUpdate ? App.updates.install() : App.updates.checkNow()
                }
                AuroraMenuItem { glyph: "info"; text: bar.tr("action.about"); onTriggered: bar.aboutClicked() }
                AuroraMenuSeparator {}
                AuroraMenuItem { glyph: "power"; danger: true; text: bar.tr("action.quit"); onTriggered: Qt.quit() }
            }
        }

        Row {
            spacing: 8
            Layout.leftMargin: 4
            IconButton {
                size: 24; iconSize: 12; glyph: "min"; tip: bar.tr("action.minimize")
                hoverColor: Theme.glassStrong
                background: Rectangle { radius: 12; color: parent.hovered ? Theme.glassStrong : Theme.glass }
                onClicked: bar.window.showMinimized()
            }
            IconButton {
                size: 24; iconSize: 12
                glyph: bar.window.visibility === Window.Maximized ? "restore" : "max"
                tip: bar.window.visibility === Window.Maximized ? bar.tr("action.restore") : bar.tr("action.maximize")
                background: Rectangle { radius: 12; color: parent.hovered ? Theme.glassStrong : Theme.glass }
                onClicked: bar.window.toggleMaximized()
            }
            IconButton {
                id: closeBtn
                size: 24; iconSize: 12; glyph: "close"; tip: bar.tr("action.close")
                iconColor: hovered ? "white" : Theme.fg2
                background: Rectangle { radius: 12; color: closeBtn.hovered ? "#e01b24" : Theme.glass }
                onClicked: bar.window.close()
            }
        }
    }
}
