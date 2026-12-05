import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Where the forecast is for: my location (GeoClue), search by name, exact coordinates, saved places.
Popup {
    id: dlg
    modal: true
    focus: true
    width: Math.min(560, parent.width - 40)
    height: Math.min(640, parent.height - 60)
    x: (parent.width - width) / 2
    y: 60
    padding: 18
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    function tr(k) { return App.lang, App.t(k) }

    background: Rectangle {
        radius: 18
        color: Theme.popup
        border.color: Theme.glassLine
    }
    Overlay.modal: Rectangle { color: Qt.rgba(0.05, 0.05, 0.12, 0.35) }
    onOpened: searchField.forceActiveFocus()

    component FieldBg: Rectangle {
        radius: 10
        color: Theme.field
        border.color: parent.activeFocus ? Theme.accent : Theme.fieldLine
    }
    component RowText: Text {
        color: Theme.fg
        font.family: Theme.uiFont
        font.pixelSize: 14
        elide: Text.ElideRight
    }

    contentItem: ColumnLayout {
        spacing: 12

        Text {
            text: dlg.tr("loc.dialog.title")
            color: Theme.fg
            font.family: Theme.displayFont; font.pixelSize: 20; font.weight: Font.Medium
        }

        // 1. my location
        AbstractButton {
            id: autoBtn
            Layout.fillWidth: true
            implicitHeight: 54
            hoverEnabled: true
            onClicked: { App.useAutoLocation(); dlg.close() }
            background: Rectangle {
                radius: 12
                color: App.location.mode === "auto" ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.14)
                     : autoBtn.hovered ? Theme.glassStrong : Theme.glass
                border.color: App.location.mode === "auto" ? Theme.accent : Theme.glassLine
            }
            contentItem: RowLayout {
                spacing: 12
                UiIcon { name: "gps"; width: 22; height: 22; color: Theme.accent; Layout.leftMargin: 12 }
                ColumnLayout {
                    spacing: 1
                    Layout.fillWidth: true
                    RowText { text: dlg.tr("loc.use_auto"); font.weight: Font.DemiBold; Layout.fillWidth: true }
                    RowText {
                        text: App.location.mode === "auto" ? (App.location.error || App.location.subtitle || "") : ""
                        visible: text.length > 0
                        color: Theme.fg3; font.pixelSize: 12; Layout.fillWidth: true
                    }
                }
                UiIcon { visible: App.location.mode === "auto"; name: "check"; width: 18; height: 18; color: Theme.accent; Layout.rightMargin: 12 }
            }
        }

        // 2. search
        TextField {
            id: searchField
            Layout.fillWidth: true
            placeholderText: dlg.tr("loc.search")
            placeholderTextColor: Theme.fg3
            color: Theme.fg
            font.family: Theme.uiFont; font.pixelSize: 14
            leftPadding: 36
            background: FieldBg {}
            UiIcon { name: "search"; width: 16; height: 16; color: Theme.fg3; x: 12; anchors.verticalCenter: parent.verticalCenter }
            onTextEdited: debounce.restart()
            Timer { id: debounce; interval: 400; onTriggered: App.searchPlaces(searchField.text) }
        }
        ListView {
            id: results
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, 200)
            visible: searchField.text.length >= 2
            clip: true
            model: App.search.results || []
            delegate: AbstractButton {
                id: res
                required property var modelData
                required property int index
                width: results.width
                implicitHeight: 46
                hoverEnabled: true
                onClicked: { App.chooseSearchResult(index); searchField.text = ""; dlg.close() }
                background: Rectangle { radius: 10; color: res.hovered ? Theme.glassStrong : "transparent" }
                contentItem: ColumnLayout {
                    spacing: 1
                    RowText { text: res.modelData.name; font.weight: Font.DemiBold; Layout.fillWidth: true; Layout.leftMargin: 10 }
                    RowText {
                        text: res.modelData.detail + " · " + res.modelData.coords
                        color: Theme.fg3; font.pixelSize: 12; Layout.fillWidth: true; Layout.leftMargin: 10
                    }
                }
            }
            footer: RowText {
                width: results.width
                visible: !App.search.busy && (App.search.results || []).length === 0
                text: App.search.error || dlg.tr("loc.search.none")
                color: Theme.fg3; font.pixelSize: 12; leftPadding: 10; topPadding: 6
            }
        }
        RowText { text: dlg.tr("loc.search.attrib"); color: Theme.fg3; font.pixelSize: 11 }

        // 3. coordinates
        Caption { text: dlg.tr("loc.coords"); Layout.topMargin: 4 }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            TextField {
                id: coordsField
                Layout.fillWidth: true
                placeholderText: dlg.tr("loc.coords.hint")
                placeholderTextColor: Theme.fg3
                color: Theme.fg
                font.family: Theme.uiFont; font.pixelSize: 14
                background: FieldBg {}
                onAccepted: useBtn.clicked()
            }
            TextField {
                id: nameField
                Layout.preferredWidth: 150
                placeholderText: dlg.tr("loc.name")
                placeholderTextColor: Theme.fg3
                color: Theme.fg
                font.family: Theme.uiFont; font.pixelSize: 14
                background: FieldBg {}
            }
            AuroraButton {
                id: useBtn
                primary: true
                text: dlg.tr("loc.coords.use")
                onClicked: {
                    const err = App.useCoordinates(coordsField.text, nameField.text)
                    coordsError.text = err
                    if (!err) { coordsField.text = ""; nameField.text = ""; dlg.close() }
                }
            }
        }
        RowText { id: coordsError; visible: text.length > 0; color: Theme.bad; font.pixelSize: 12 }

        // 4. saved places
        Caption { text: dlg.tr("loc.saved"); Layout.topMargin: 4 }
        ListView {
            id: saved
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: App.places
            delegate: AbstractButton {
                id: pl
                required property var modelData
                required property int index
                width: saved.width
                implicitHeight: 44
                hoverEnabled: true
                onClicked: { App.choosePlace(index); dlg.close() }
                background: Rectangle {
                    radius: 10
                    color: pl.modelData.active ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.14)
                         : pl.hovered ? Theme.glassStrong : "transparent"
                }
                contentItem: RowLayout {
                    spacing: 8
                    UiIcon { name: "pin"; width: 16; height: 16; color: pl.modelData.active ? Theme.accent : Theme.fg3; Layout.leftMargin: 10 }
                    RowText { text: pl.modelData.name; font.weight: Font.DemiBold }
                    RowText { text: pl.modelData.coords; color: Theme.fg3; font.pixelSize: 12; Layout.fillWidth: true }
                    IconButton { glyph: "trash"; tip: dlg.tr("loc.remove"); size: 28; iconSize: 15; onClicked: App.removePlace(pl.index) }
                }
            }
        }
        RowText { visible: App.places.length === 0; text: dlg.tr("loc.saved.none"); color: Theme.fg3; font.pixelSize: 12 }
        Text {
            text: dlg.tr("loc.auto.note"); color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 11
            wrapMode: Text.WordWrap; Layout.fillWidth: true
        }
    }
}
