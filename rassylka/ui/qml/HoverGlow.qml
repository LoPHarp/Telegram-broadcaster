import QtQuick

// Lights up its parent under the pointer and marks it as clickable. Put it inside anything with its own MouseArea.
Rectangle {
    id: root
    anchors.fill: parent
    color: Theme.light ? "#000000" : "#FFFFFF"
    opacity: hover.hovered && enabled ? 0.08 : 0
    Behavior on opacity { NumberAnimation { duration: Theme.d(120) } }
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
}
