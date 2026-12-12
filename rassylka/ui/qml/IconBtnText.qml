import QtQuick

Item {
    id: root
    property string label: ""
    property bool bold: false
    property bool italic: false
    property string tip: ""
    signal clicked()
    width: 24; height: 24
    Rectangle { anchors.fill: parent; radius: Theme.radius; color: ma.containsMouse ? Theme.hover : "transparent" }
    Text { anchors.centerIn: parent; text: root.label; color: Theme.textMenu; font.pixelSize: Theme.fs; font.family: Theme.font
           font.bold: root.bold; font.italic: root.italic }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
    Tip { text: root.tip; shown: ma.containsMouse }
}
