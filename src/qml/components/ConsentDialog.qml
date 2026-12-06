import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// "Show the weather where you are?" – asked once, before the app talks to GeoClue (first start,
// or "My location" after a no). The answer is remembered (App.setLocationConsent) and can be
// changed in Settings → Privacy. Esc / a click outside leaves the question open for later.
Popup {
    id: dlg
    objectName: "consentDialog"
    signal pickPlace()
    modal: true
    focus: true
    width: Math.min(520, parent.width - 48)
    x: Math.round((parent.width - width) / 2)
    y: Math.round((parent.height - height) / 2)
    padding: 0
    closePolicy: Popup.CloseOnEscape
    function tr(k) { return App.lang, App.t(k) }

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
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1 }
            height: 150
            topLeftRadius: 21; topRightRadius: 21
            gradient: Gradient {
                GradientStop { position: 0; color: Theme.dark ? "#14183a" : "#ece8fd" }
                GradientStop { position: 1; color: Theme.popup }
            }
        }
    }

    contentItem: ColumnLayout {
        spacing: 14
        // the popup's own padding is 0: margins here keep the layout's implicit size right
        Item { Layout.preferredHeight: 12 }
        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            width: 64; height: 64; radius: 32
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#8b5cf6" }
                GradientStop { position: 1; color: "#22d3ee" }
            }
            UiIcon { anchors.centerIn: parent; name: "gps"; width: 32; height: 32; color: "white" }
        }
        Text {
            objectName: "consentTitle"
            text: dlg.tr("consent.title")
            color: Theme.fg; font.family: Theme.displayFont; font.pixelSize: 22; font.weight: Font.Medium
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
            Layout.fillWidth: true; Layout.leftMargin: 28; Layout.rightMargin: 28
        }
        Text {
            text: dlg.tr("consent.body")
            color: Theme.fg2; font.family: Theme.uiFont; font.pixelSize: 14; lineHeight: 1.15
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
            Layout.fillWidth: true; Layout.leftMargin: 28; Layout.rightMargin: 28
        }
        Text {
            text: dlg.tr("consent.note")
            color: Theme.fg3; font.family: Theme.uiFont; font.pixelSize: 12
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
            Layout.fillWidth: true; Layout.leftMargin: 28; Layout.rightMargin: 28
        }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: 4
            spacing: 10
            AuroraButton {
                objectName: "consentDeny"
                text: dlg.tr("consent.deny")
                onClicked: { App.setLocationConsent(false); dlg.close(); dlg.pickPlace() }
            }
            AuroraButton {
                objectName: "consentAllow"
                primary: true
                text: dlg.tr("consent.allow")
                onClicked: { App.setLocationConsent(true); dlg.close() }
            }
        }
        Item { Layout.preferredHeight: 14 }
    }
}
