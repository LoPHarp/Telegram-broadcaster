import QtQuick

// One strip of segments Пн…Вс; several can be selected (accent).
Rectangle {
    id: root
    property var selected: []
    signal toggled(int day)
    implicitHeight: 24
    radius: Theme.radius
    color: Theme.bg
    border.color: Theme.border
    clip: true
    Row {
        x: 1; y: 1; width: parent.width - 2; height: parent.height - 2
        Repeater {
            model: 7
            Rectangle {
                property bool on: root.selected.indexOf(index) >= 0
                width: parent.width / 7; height: parent.height
                color: on ? Theme.accent : (ma.containsMouse ? Theme.hover : "transparent")
                Rectangle { visible: index > 0; width: 1; height: parent.height; color: parent.on ? Theme.panel : Theme.border }
                Text { anchors.centerIn: parent; text: backend.s.wd_short.split(",")[index]; color: parent.on ? "white" : Theme.text2
                       font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.toggled(index) }
            }
        }
    }
}
