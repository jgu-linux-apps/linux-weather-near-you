import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// The Moon, big: opened by clicking the Moon tile. The same data as the tile (present_moon) laid
// out roomy: a large photo-like Moon, phase and numbers, today's arc across the whole width, the
// next four principal phases and the phases for 14 days. Aurora sheet like Settings.
Popup {
    id: dlg
    objectName: "moonDialog"
    readonly property var m: App.view.moon || ({})
    readonly property bool mirror: m.mirror === true
    modal: true
    focus: true
    width: Math.min(860, parent.width - 48)
    height: Math.min(implicitHeight, parent.height - 48)
    x: Math.round((parent.width - width) / 2)
    y: Math.round((parent.height - height) / 2)
    padding: 0
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    function tr(k) { return App.lang, App.t(k) }
    function src(i) { return System.root + "icons/moon/moon-" + (i < 10 ? "0" : "") + i + ".png" }

    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 160; easing.type: Easing.OutCubic }
        NumberAnimation { property: "scale"; from: 0.97; to: 1; duration: 180; easing.type: Easing.OutCubic }
    }
    exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 120 } }
    Overlay.modal: Rectangle { color: Theme.dark ? Qt.rgba(0.02, 0.02, 0.08, 0.60) : Qt.rgba(0.12, 0.10, 0.30, 0.30) }

    background: Rectangle {
        radius: 22
        color: Theme.popup
        border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(0.43, 0.30, 1, 0.22)
        clip: true
        // night-sky glow behind the Moon
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1 }
            height: 330
            topLeftRadius: 21; topRightRadius: 21
            gradient: Gradient {
                GradientStop { position: 0; color: Theme.dark ? "#0b1030" : "#e7e3fb" }
                GradientStop { position: 1; color: Theme.popup }
            }
        }
    }

    component Cell: Rectangle {
        id: cell
        property string caption
        property string value
        Layout.fillWidth: true
        implicitHeight: 70
        radius: 14
        color: Theme.glassStrong
        border.color: Theme.glassLine
        ColumnLayout {
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 14 }
            spacing: 3
            Caption { text: cell.caption }
            Text { text: cell.value; color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 20
                   font.features: { "tnum": 1 }; elide: Text.ElideRight; Layout.fillWidth: true }
        }
    }

    contentItem: Flickable {
        id: flick
        implicitHeight: body.implicitHeight + 40
        contentHeight: body.implicitHeight + 40
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: flick.contentHeight > flick.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }

        ColumnLayout {
            id: body
            x: 24; y: 20
            width: flick.width - 48
            spacing: 12

            // ---- the Moon and its numbers
            RowLayout {
                Layout.fillWidth: true
                spacing: 26
                Image {
                    id: bigMoon
                    objectName: "moonDialogImage"
                    Layout.preferredWidth: 216; Layout.preferredHeight: 216
                    Layout.alignment: Qt.AlignTop
                    source: dlg.m.frame !== undefined ? dlg.src(dlg.m.frame) : ""
                    sourceSize: Qt.size(256, 256)
                    mirror: dlg.mirror
                    smooth: true; mipmap: true
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.alignment: Qt.AlignTop
                    spacing: 6
                    RowLayout {
                        Layout.fillWidth: true
                        Caption { text: dlg.tr("moon.title"); Layout.fillWidth: true }
                        IconButton {
                            glyph: "close"; tip: dlg.tr("action.close"); size: 34
                            onClicked: dlg.close()
                        }
                    }
                    Text {
                        text: dlg.m.phase || ""
                        color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 32; font.weight: Font.Medium
                        wrapMode: Text.WordWrap; Layout.fillWidth: true
                    }
                    Row {
                        spacing: 6
                        Text { id: pctBig; text: dlg.m.pct || "—"; color: Theme.fg
                               font.family: Theme.displayFont; font.pixelSize: 44; font.weight: Font.Light }
                        Text { text: "% " + dlg.tr("moon.light"); color: Theme.fg2
                               font.family: Theme.uiFont; font.pixelSize: 15; anchors.baseline: pctBig.baseline }
                    }
                    Text { text: dlg.m.soon || ""; color: Theme.accent; font.family: Theme.uiFont; font.pixelSize: 14
                           font.weight: Font.DemiBold }
                    GridLayout {
                        Layout.fillWidth: true
                        Layout.topMargin: 6
                        columns: 2; rowSpacing: 8; columnSpacing: 8
                        Cell { caption: dlg.tr("moon.rise"); value: "↑ " + (dlg.m.rise || "—") }
                        Cell { caption: dlg.tr("moon.set"); value: "↓ " + (dlg.m.set || "—") }
                        Cell { caption: dlg.tr("moon.age"); value: dlg.m.age || "—" }
                        Cell { caption: dlg.tr("moon.distance"); value: dlg.m.distance || "—" }
                    }
                }
            }

            // ---- today's arc, full width
            Caption { text: dlg.tr("moon.today") }
            MoonSky {
                objectName: "moonDialogSky"
                Layout.fillWidth: true
                Layout.preferredHeight: 130
                moon: dlg.m
                arcShare: 1
                arcTop: 0
                showStrip: false
                bigMax: 60
            }

            // ---- next principal phases
            Caption { text: dlg.tr("moon.next"); Layout.topMargin: 10 }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: dlg.m.next || []
                    delegate: Rectangle {
                        id: card
                        required property var modelData
                        Layout.fillWidth: true
                        implicitHeight: 74
                        radius: 14
                        color: Theme.glassStrong
                        border.color: Theme.glassLine
                        RowLayout {
                            anchors.fill: parent
                            anchors.margins: 12
                            spacing: 10
                            Image {
                                Layout.preferredWidth: 46; Layout.preferredHeight: 46
                                source: dlg.src(card.modelData.frame)
                                sourceSize: Qt.size(96, 96)
                                mirror: dlg.mirror
                                smooth: true; mipmap: true
                            }
                            ColumnLayout {
                                spacing: 2
                                Layout.fillWidth: true
                                Text { text: card.modelData.name; color: Theme.fg
                                       font.family: Theme.uiFont; font.pixelSize: 14; font.weight: Font.DemiBold
                                       elide: Text.ElideRight; Layout.fillWidth: true }
                                Text { text: card.modelData.when; color: Theme.fg2
                                       font.family: Theme.uiFont; font.pixelSize: 12
                                       elide: Text.ElideRight; Layout.fillWidth: true }
                            }
                        }
                    }
                }
            }

            // ---- 14 days
            Caption { text: dlg.tr("moon.days14"); Layout.topMargin: 6 }
            Row {
                id: days
                Layout.fillWidth: true
                readonly property var list: dlg.m.strip14 || []
                readonly property real cell: width / Math.max(1, list.length)
                Repeater {
                    model: days.list
                    delegate: Column {
                        required property var modelData
                        required property int index
                        width: days.cell
                        spacing: 4
                        Image {
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: Math.min(40, days.cell - 8); height: width
                            source: dlg.src(parent.modelData.frame)
                            sourceSize: Qt.size(80, 80)
                            mirror: dlg.mirror
                            smooth: true; mipmap: true
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: parent.modelData.label
                            color: parent.index === 0 ? Theme.accent : Theme.fg3
                            font.family: Theme.uiFont; font.pixelSize: 12
                            font.weight: parent.index === 0 ? Font.DemiBold : Font.Normal
                        }
                    }
                }
            }

            Text {
                text: dlg.tr("moon.note")
                color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 11
                wrapMode: Text.WordWrap; Layout.fillWidth: true; Layout.topMargin: 4
            }
        }
    }
}
