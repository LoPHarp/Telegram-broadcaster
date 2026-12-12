import QtQuick

Item {
    id: root
    property bool checked: false
    property string text: ""
    property string sub: ""
    signal clicked()
    implicitHeight: col.implicitHeight
    implicitWidth: 400
    Rectangle {
        id: dot
        width: 13; height: 13; radius: 7; y: 2
        color: Theme.bg; border.width: 1
        border.color: root.checked ? Theme.accent : (ma.containsMouse ? Theme.text2 : Theme.borderStrong)
        Rectangle { anchors.centerIn: parent; width: 7; height: 7; radius: 4; color: Theme.accent; visible: root.checked }
    }
    Column {
        id: col; anchors.left: dot.right; anchors.leftMargin: 8; anchors.right: parent.right; spacing: 2
        Text { text: root.text; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; wrapMode: Text.WordWrap; width: parent.width }
        Text { visible: root.sub !== ""; text: root.sub; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
               wrapMode: Text.WordWrap; width: parent.width }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
}
