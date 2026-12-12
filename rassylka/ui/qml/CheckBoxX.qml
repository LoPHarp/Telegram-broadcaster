import QtQuick

Item {
    id: root
    property bool checked: false
    property string text: ""
    property real fontSize: Theme.fs
    property color textColor: Theme.textMenu
    signal toggled(bool value)
    implicitWidth: row.implicitWidth
    implicitHeight: Math.max(16, lbl.implicitHeight)
    opacity: enabled ? 1 : 0.45
    Row {
        id: row; spacing: 6
        anchors.verticalCenter: parent.verticalCenter
        Rectangle {
            width: 13; height: 13; radius: Theme.radiusSmall
            anchors.verticalCenter: parent.verticalCenter
            color: root.checked ? Theme.accent : Theme.bg
            border.color: root.checked ? Theme.accent : (ma.containsMouse ? Theme.text2 : Theme.borderStrong)
            Icon { anchors.centerIn: parent; name: "check"; size: 11; stroke: 2.4; color: "white"; visible: root.checked }
        }
        Text { id: lbl; visible: root.text !== ""; text: root.text; color: root.textColor; font.pixelSize: root.fontSize
               font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.toggled(!root.checked) }
}
