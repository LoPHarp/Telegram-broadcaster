import QtQuick

Item {
    id: root
    property string icon: ""
    property real size: 22
    property real iconSize: 14
    property color color: Theme.text2
    property string tip: ""
    property bool dot: false          // small red square: unseen errors
    property bool active: false
    property bool framed: false       // with a border, like an input
    signal clicked()
    width: size; height: size
    opacity: enabled ? 1 : 0.4
    scale: ma.pressed ? 0.9 : 1
    Behavior on scale { NumberAnimation { duration: Theme.d(90); easing.type: Easing.OutCubic } }

    Rectangle {
        anchors.fill: parent; radius: Theme.radius
        color: root.active ? Theme.accentSoft : (ma.containsMouse ? Theme.hover : (root.framed ? Theme.bg : "transparent"))
        border.width: root.framed ? 1 : 0
        border.color: Theme.border
        Behavior on color { ColorAnimation { duration: Theme.d(120) } }
    }
    Icon { anchors.centerIn: parent; name: root.icon; size: root.iconSize; color: root.active ? Theme.selText : ma.containsMouse && Qt.colorEqual(root.color, Theme.text2) ? Theme.text : root.color
           scale: ma.containsMouse && root.enabled ? 1.15 : 1
           Behavior on scale { NumberAnimation { duration: Theme.d(130); easing.type: Easing.OutBack } } }
    Rectangle {
        visible: root.dot
        width: 7; height: 7; radius: 1; color: Theme.error
        anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 3
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
    Tip { text: root.tip; shown: ma.containsMouse && root.tip !== "" }
}
