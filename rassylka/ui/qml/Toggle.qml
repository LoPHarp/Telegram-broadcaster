import QtQuick

// Square toggle 24×13 (REDESIGN §1).
Item {
    id: root
    property bool checked: false
    property bool inverted: false   // on a selected (accentSoft) row: white track, accent knob
    signal toggled(bool value)
    implicitWidth: 24
    implicitHeight: 13
    opacity: enabled ? 1 : 0.4

    Rectangle {
        anchors.fill: parent
        radius: Theme.radiusSmall
        color: root.checked ? (root.inverted ? "#FFFFFF" : Theme.accent) : Theme.borderStrong
        Behavior on color { ColorAnimation { duration: Theme.d(150) } }
        border.color: hover.hovered ? Qt.lighter(color, 1.25) : "transparent"
    }
    Rectangle {
        width: 9; height: 9; radius: 1
        y: 2
        x: root.checked ? parent.width - width - 2 : 2
        color: root.checked ? (root.inverted ? Theme.accent : "#FFFFFF") : Theme.text2
        Behavior on x { NumberAnimation { duration: Theme.d(150); easing.type: Easing.OutCubic } }
    }
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: root.toggled(!root.checked) }
}
