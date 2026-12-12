import QtQuick
import QtQuick.Controls

// "Deszcz | Śnieg": one switch state for the whole app (App.precipMode). The thumb slides to the
// chosen side; a small dot marks the other side when it also has something in the next 24 hours.
Item {
    id: sw
    objectName: "precipSwitch"
    property bool mini: false
    readonly property bool snow: App.precipMode === "snow"
    readonly property var cur: (App.view || {}).current || ({})
    readonly property bool otherHasData: snow ? !!cur.rainAlso : (cur.snow24Raw || 0) >= 0.1
    readonly property real segW: Math.max(rainText.implicitWidth, snowText.implicitWidth) + (mini ? 16 : 26)
    function tr(k) { return App.lang, App.t(k) }

    implicitWidth: segW * 2 + 6
    implicitHeight: mini ? 22 : 28

    Rectangle {
        anchors.fill: parent
        radius: mini ? 8 : 10
        color: Theme.glass; border.color: Theme.glassLine
    }
    Rectangle {                     // the thumb
        id: thumb
        y: 3; width: sw.segW; height: sw.height - 6
        x: sw.snow ? 3 + sw.segW : 3
        radius: sw.mini ? 6 : 7
        color: Theme.glassStrong; border.color: Theme.fieldLine
        Behavior on x { enabled: App.animations; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
    }
    Row {
        x: 3; height: parent.height
        Repeater {
            model: ["rain", "snow"]
            delegate: AbstractButton {
                id: seg
                required property string modelData
                required property int index
                objectName: "precipSwitch_" + modelData
                readonly property bool on: App.precipMode === modelData
                width: sw.segW; height: sw.height
                onClicked: App.setPrecipMode(modelData)
                ToolTip.visible: hovered && !sw.mini
                ToolTip.delay: 700
                ToolTip.text: sw.tr("pk.tip")
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                background: Item {}
                contentItem: Item {
                    Text {
                        id: label
                        anchors.centerIn: parent
                        text: sw.tr("pk." + seg.modelData)
                        color: seg.on ? (seg.modelData === "snow" ? Theme.snow : Theme.rain) : Theme.fg2
                        font.family: Theme.uiFont; font.pixelSize: sw.mini ? 10.5 : 12
                        font.weight: seg.on ? Font.DemiBold : Font.Normal
                    }
                    Rectangle {             // the other side has data too (e.g. sleet)
                        visible: !seg.on && sw.otherHasData
                        x: label.x + label.width + 3; y: label.y + 1
                        width: 4; height: 4; radius: 2
                        color: seg.modelData === "snow" ? Theme.snow : Theme.rain
                    }
                }
            }
        }
    }
    // hidden texts measure both labels, so both halves have the same width
    Text { id: rainText; visible: false; text: sw.tr("pk.rain"); font.family: Theme.uiFont; font.pixelSize: sw.mini ? 10.5 : 12; font.weight: Font.DemiBold }
    Text { id: snowText; visible: false; text: sw.tr("pk.snow"); font.family: Theme.uiFont; font.pixelSize: sw.mini ? 10.5 : 12; font.weight: Font.DemiBold }
}
