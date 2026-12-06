import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Settings and About in the Aurora look: a glass sheet centred in the window with an aurora glow
// header, sections as cards with uniform rows (text left, control right), gradient switches.
Popup {
    id: dlg
    objectName: "settingsDialog"
    property bool about: false
    modal: true
    focus: true
    width: Math.min(dlg.about ? 560 : 640, parent.width - 48)
    height: Math.min(implicitHeight, parent.height - 64)
    x: Math.round((parent.width - width) / 2)
    y: Math.round((parent.height - height) / 2)
    padding: 0
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    function tr(k) { return App.lang, App.t(k) }

    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 160; easing.type: Easing.OutCubic }
        NumberAnimation { property: "scale"; from: 0.97; to: 1; duration: 180; easing.type: Easing.OutCubic }
    }
    exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 120 } }

    Overlay.modal: Rectangle { color: Theme.dark ? Qt.rgba(0.02, 0.02, 0.08, 0.55) : Qt.rgba(0.12, 0.10, 0.30, 0.28) }

    background: Rectangle {
        radius: 22
        color: Theme.popup
        border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(0.43, 0.30, 1, 0.22)
        // aurora glow behind the header: gradient band fading into the sheet
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1 }
            height: 120
            topLeftRadius: 21; topRightRadius: 21
            opacity: Theme.dark ? 0.30 : 0.22
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Theme.gradA }
                GradientStop { position: 1; color: Theme.gradB }
            }
        }
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1 }
            height: 120
            topLeftRadius: 21; topRightRadius: 21
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(Theme.popup.r, Theme.popup.g, Theme.popup.b, 0.15) }
                GradientStop { position: 1; color: Theme.popup }
            }
        }
    }

    // ---- building blocks
    component Label2: Text { color: Theme.fg; font.family: Theme.uiFont; font.pixelSize: 14; font.weight: Font.DemiBold }
    component Note: Text { color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 12; wrapMode: Text.WordWrap; Layout.fillWidth: true
                           lineHeight: 1.08 }

    component Choice: Rectangle {
        id: ch
        property var options: []          // [[value, label]]
        property string value: ""
        signal picked(string value)
        radius: 11
        color: Theme.dark ? Qt.rgba(1, 1, 1, 0.05) : Qt.rgba(1, 1, 1, 0.9)
        border.color: Theme.fieldLine
        implicitHeight: 34
        implicitWidth: chRow.implicitWidth + 6
        Row {
            id: chRow
            anchors.centerIn: parent
            spacing: 2
            Repeater {
                model: ch.options
                delegate: AbstractButton {
                    id: opt
                    required property var modelData
                    readonly property bool on: ch.value === modelData[0]
                    implicitHeight: 28
                    implicitWidth: optText.implicitWidth + 24
                    hoverEnabled: true
                    onClicked: ch.picked(modelData[0])
                    Accessible.name: modelData[1]
                    background: Rectangle {
                        radius: 8
                        gradient: opt.on ? g : null
                        color: opt.hovered ? Theme.glassStrong : "transparent"
                        Gradient { id: g; orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: Theme.gradA } GradientStop { position: 1; color: Theme.gradB } }
                    }
                    contentItem: Text {
                        id: optText
                        text: opt.modelData[1]
                        color: opt.on ? "white" : Theme.fg2
                        font.family: Theme.uiFont; font.pixelSize: 13; font.weight: opt.on ? Font.DemiBold : Font.Medium
                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                    }
                }
            }
        }
    }

    component AuroraSwitch: AbstractButton {
        id: sw
        checkable: true
        implicitWidth: 46; implicitHeight: 26
        hoverEnabled: true
        background: Rectangle {
            radius: 13
            color: sw.checked ? "transparent" : (Theme.dark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(0.12, 0.10, 0.23, 0.12))
            border.color: sw.checked ? "transparent" : Theme.fieldLine
            gradient: sw.checked ? swg : null
            Gradient { id: swg; orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Theme.gradA } GradientStop { position: 1; color: Theme.gradB } }
            Rectangle {
                width: 20; height: 20; radius: 10; y: 3
                x: sw.checked ? parent.width - width - 3 : 3
                color: "white"
                border.color: sw.checked ? "transparent" : Qt.rgba(0, 0, 0, 0.08)
                Behavior on x { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
            }
        }
        contentItem: Item {}
    }

    // a section: small caption + a card holding rows
    component Section: ColumnLayout {
        id: sec
        property string title
        property string glyph
        default property alias rows: inner.data
        Layout.fillWidth: true
        spacing: 8
        RowLayout {
            spacing: 6
            Layout.leftMargin: 4
            UiIcon { name: sec.glyph; width: 14; height: 14; color: Theme.accent; visible: sec.glyph.length > 0 }
            Caption { text: sec.title }
        }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: inner.implicitHeight
            radius: 16
            color: Theme.dark ? Qt.rgba(1, 1, 1, 0.04) : Qt.rgba(0.43, 0.30, 1, 0.045)
            border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(0.43, 0.30, 1, 0.12)
            ColumnLayout {
                id: inner
                anchors { left: parent.left; right: parent.right; top: parent.top }
                spacing: 0
            }
        }
    }

    // a row: title (+ note) on the left, the control on the right; a hairline above unless first
    component SetRow: Item {
        id: row
        property string title
        property string body
        property bool first: false
        default property alias control: slot.data
        Layout.fillWidth: true
        implicitHeight: Math.max(textCol.implicitHeight, slot.childrenRect.height) + 26
        Rectangle { visible: !row.first; anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 16; rightMargin: 16 }
                    height: 1; color: Theme.hair }
        ColumnLayout {
            id: textCol
            anchors { left: parent.left; right: slot.left; verticalCenter: parent.verticalCenter; leftMargin: 16; rightMargin: 16 }
            spacing: 3
            Label2 { text: row.title; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Note { text: row.body; visible: row.body.length > 0 }
        }
        Item {
            id: slot
            anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
            width: childrenRect.width; height: childrenRect.height
        }
    }

    component SwitchRow: SetRow {
        id: swr
        property bool checked
        signal toggled(bool on)
        AuroraSwitch {
            checked: swr.checked
            Accessible.name: swr.title
            onClicked: swr.toggled(checked)
        }
    }

    contentItem: ColumnLayout {
        spacing: 0
        implicitHeight: head.implicitHeight + flick.implicitHeight + 1

        // ---- header
        RowLayout {
            id: head
            Layout.fillWidth: true
            Layout.margins: 20
            Layout.bottomMargin: 14
            spacing: 14
            Rectangle {                                   // icon tile
                visible: !dlg.about
                implicitWidth: 42; implicitHeight: 42; radius: 13
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: Theme.gradA } GradientStop { position: 1; color: Theme.gradB } }
                UiIcon { anchors.centerIn: parent; name: "sliders"; width: 22; height: 22; color: "white"; lineWidth: 2.2 }
            }
            Image {
                visible: dlg.about
                source: System.root + "icons/hicolor/scalable/apps/linux-weather-near-you-" + (Theme.dark ? "dark" : "light") + ".svg"
                sourceSize: Qt.size(128, 128)
                Layout.preferredWidth: 64; Layout.preferredHeight: 64
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    objectName: "dialogTitle"
                    text: dlg.about ? dlg.tr("about.name") : dlg.tr("set.title")
                    color: Theme.fg
                    font.family: Theme.displayFont; font.pixelSize: dlg.about ? 24 : 22; font.weight: Font.Medium
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                Text {
                    text: dlg.about ? App.tf("about.sub", App.version) : dlg.tr("about.name") + " " + App.version
                    color: Theme.fg3
                    font.family: Theme.uiFont; font.pixelSize: 12
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
            }
            IconButton {
                glyph: "close"; tip: dlg.tr("action.close"); size: 34
                Layout.alignment: Qt.AlignTop
                onClicked: dlg.close()
            }
        }

        Flickable {
            id: flick
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: width
            contentHeight: body.implicitHeight + 22
            implicitHeight: body.implicitHeight + 22
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: flick.contentHeight > flick.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }

            ColumnLayout {
                id: body
                x: 20
                width: flick.width - 40
                spacing: 18

                // ---- about
                ColumnLayout {
                    visible: dlg.about
                    Layout.fillWidth: true
                    spacing: 14
                    Text { text: dlg.tr("about.body"); color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 14
                           wrapMode: Text.WordWrap; Layout.fillWidth: true; lineHeight: 1.1 }
                    Text { text: dlg.tr("about.by"); color: Theme.fg; font.family: Theme.uiFont; font.pixelSize: 13
                           font.weight: Font.Medium; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                    Section {
                        title: dlg.tr("about.sources")
                        Text {
                            Layout.fillWidth: true
                            Layout.margins: 16
                            textFormat: Text.StyledText
                            linkColor: Theme.accent
                            color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 12
                            wrapMode: Text.WordWrap; lineHeight: 1.25
                            text: dlg.tr("about.credits")
                            onLinkActivated: (link) => Qt.openUrlExternally(link)
                            HoverHandler { cursorShape: parent.hoveredLink ? Qt.PointingHandCursor : Qt.ArrowCursor }
                        }
                    }
                }

                // ---- settings
                Section {
                    visible: !dlg.about
                    title: dlg.tr("set.sec.look")
                    SetRow {
                        first: true
                        title: dlg.tr("set.language")
                        Choice { options: [["pl", "Polski"], ["en", "English"]]; value: App.lang; onPicked: (v) => App.setLanguage(v) }
                    }
                    SetRow {
                        title: dlg.tr("set.theme")
                        Choice {
                            options: [["system", dlg.tr("set.theme.system")], ["light", dlg.tr("set.theme.light")], ["dark", dlg.tr("set.theme.dark")]]
                            value: App.theme
                            onPicked: (v) => App.setTheme(v)
                        }
                    }
                    SetRow {
                        title: dlg.tr("set.units.temp")
                        Choice { options: [["c", "°C"], ["f", "°F"]]; value: App.tempUnit; onPicked: (v) => App.setTempUnit(v) }
                    }
                    SetRow {
                        title: dlg.tr("set.units.wind")
                        Choice { options: [["kmh", "km/h"], ["ms", "m/s"], ["mph", "mph"]]; value: App.windUnit; onPicked: (v) => App.setWindUnit(v) }
                    }
                    SwitchRow {
                        title: dlg.tr("set.anim"); body: dlg.tr("set.anim.body")
                        checked: App.animations
                        onToggled: (on) => App.setAnimations(on)
                    }
                }

                Section {
                    visible: !dlg.about
                    title: dlg.tr("set.sec.alerts")
                    SwitchRow {
                        first: true
                        title: dlg.tr("set.alerts"); body: dlg.tr("set.alerts.body")
                        checked: App.alertsOn
                        onToggled: (on) => App.setAlerts(on)
                    }
                    Flow {
                        visible: App.alertsOn
                        Layout.fillWidth: true
                        Layout.leftMargin: 16; Layout.rightMargin: 16; Layout.bottomMargin: 14
                        spacing: 8
                        Repeater {
                            model: ["rain", "snow", "storm"]
                            delegate: AbstractButton {
                                id: chip
                                required property string modelData
                                readonly property bool on: App.alertKinds[modelData] === true
                                implicitHeight: 30; implicitWidth: chipT.implicitWidth + 42
                                hoverEnabled: true
                                onClicked: App.setAlertKind(modelData, !on)
                                background: Rectangle {
                                    radius: 15
                                    color: chip.on ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.14)
                                                   : chip.hovered ? Theme.glassStrong : "transparent"
                                    border.color: chip.on ? Theme.accent : Theme.fieldLine
                                }
                                contentItem: Row {
                                    spacing: 6
                                    leftPadding: 11
                                    UiIcon { name: chip.on ? "check" : "plus"; width: 14; height: 14; color: chip.on ? Theme.accent : Theme.fg3
                                             anchors.verticalCenter: parent.verticalCenter }
                                    Text { id: chipT; text: dlg.tr("set.alerts." + chip.modelData); color: Theme.fg
                                           font.family: Theme.uiFont; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
                                }
                            }
                        }
                    }
                    SwitchRow {
                        title: dlg.tr("set.lightning"); body: dlg.tr("set.lightning.body")
                        checked: App.lightningOn
                        onToggled: (on) => App.setLightning(on)
                    }
                }

                Section {
                    visible: !dlg.about
                    title: dlg.tr("set.sec.desktop")
                    SwitchRow {
                        first: true
                        title: dlg.tr("set.dock"); body: dlg.tr("set.dock.body")
                        checked: App.dockTemp
                        onToggled: (on) => App.setDockTemp(on)
                    }
                    SwitchRow {
                        title: dlg.tr("set.tray"); body: dlg.tr("set.tray.body")
                        checked: App.tray
                        onToggled: (on) => App.setTray(on)
                    }
                    SwitchRow {
                        title: dlg.tr("set.closeToTray"); body: dlg.tr("set.closeToTray.body")
                        checked: App.closeToTray
                        onToggled: (on) => App.setCloseToTray(on)
                    }
                }

                Section {
                    visible: !dlg.about
                    title: dlg.tr("set.sec.privacy")
                    SwitchRow {
                        objectName: "geoConsentRow"
                        first: true
                        title: dlg.tr("set.geo"); body: dlg.tr("set.geo.body")
                        checked: App.locationConsent === "yes"
                        onToggled: (on) => App.setLocationConsent(on)
                    }
                    SwitchRow {
                        title: dlg.tr("set.reverse"); body: dlg.tr("set.reverse.body")
                        checked: App.reverseGeocoding
                        onToggled: (on) => App.setReverseGeocoding(on)
                    }
                }

                Section {
                    visible: !dlg.about
                    title: dlg.tr("upd.sec")
                    SwitchRow {
                        objectName: "updateAutoRow"
                        first: true
                        title: dlg.tr("upd.auto"); body: dlg.tr("upd.auto.body")
                        checked: App.updates.auto
                        onToggled: (on) => App.updates.setAuto(on)
                    }
                    SetRow {
                        title: dlg.tr("upd.now")
                        body: App.updates.state === "checking" ? dlg.tr("upd.checking")
                            : App.updates.hasUpdate ? App.tf("upd.avail.title", App.updates.version)
                            : App.tf("upd.now.body", App.updates.current)
                        AuroraButton {
                            objectName: "updateCheckButton"
                            text: App.updates.installed ? dlg.tr("upd.restart")
                                : App.updates.hasUpdate ? dlg.tr("upd.install") : dlg.tr("upd.now")
                            primary: App.updates.hasUpdate
                            enabled: ["checking", "downloading", "installing"].indexOf(App.updates.state) < 0
                            onClicked: App.updates.installed ? App.updates.restart()
                                     : App.updates.hasUpdate ? App.updates.install() : App.updates.checkNow()
                        }
                    }
                }
            }
        }
    }
}
