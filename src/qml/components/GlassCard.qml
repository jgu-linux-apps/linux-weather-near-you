import QtQuick

// Translucent Aurora surface. No live blur in 0.0.2 (a blur pass per card costs GPU on every frame
// the background animates); the translucency + hairline border give the glass look.
Rectangle {
    color: Theme.glass
    radius: Theme.radius
    border.color: Theme.glassLine
    border.width: 1
}
