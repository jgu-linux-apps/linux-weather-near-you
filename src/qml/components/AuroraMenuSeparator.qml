import QtQuick
import QtQuick.Controls

// Hairline between groups of AuroraMenu items.
MenuSeparator {
    topPadding: 5
    bottomPadding: 5
    leftPadding: 12
    rightPadding: 12
    contentItem: Rectangle {
        implicitWidth: 180
        implicitHeight: 1
        color: Theme.hair
    }
}
