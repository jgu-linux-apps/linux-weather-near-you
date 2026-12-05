import QtQuick
import QtQuick.Controls

// The ☰ menu in the Aurora look: a rounded popup sheet with a thin aurora line at the top,
// items with line icons, a gradient highlight on hover and a switch for checkable items.
Menu {
    id: menu
    padding: 6
    topPadding: 8
    bottomPadding: 8
    margins: 8
    // as wide as the widest item, never narrower than 232 px (nothing gets elided)
    width: {
        let w = 232
        for (let i = 0; i < count; ++i) {
            const it = itemAt(i)
            if (it) w = Math.max(w, it.implicitWidth + leftPadding + rightPadding)
        }
        return w
    }
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.animate ? 140 : 0 }
        NumberAnimation { property: "scale"; from: 0.96; to: 1; duration: Theme.animate ? 140 : 0; easing.type: Easing.OutCubic }
    }
    exit: Transition {
        NumberAnimation { property: "opacity"; from: 1; to: 0; duration: Theme.animate ? 100 : 0 }
    }
    transformOrigin: Item.TopRight

    background: Rectangle {
        implicitWidth: 232
        radius: 16
        color: Theme.popup
        border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(0.43, 0.30, 1, 0.22)
        Rectangle {                   // thin aurora line along the top edge (not a glow: it looked like a selected row)
            anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 16; rightMargin: 16; topMargin: 1 }
            height: 2
            radius: 1
            opacity: Theme.dark ? 0.75 : 0.6
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Theme.gradA }
                GradientStop { position: 1; color: Theme.gradB }
            }
        }
    }
}
