import QtQuick

Item {
    id: root
    property bool checked: false
    property string text: ""
    property real fontSize: Theme.fs
    property color textColor: Theme.textMenu
    signal toggled(bool value)
    // measured apart from the label: a shortened label must not make its own place smaller
    implicitWidth: 13 + (root.text !== "" ? 6 + Math.ceil(tmx.advanceWidth) + 2 : 0)
    TextMetrics { id: tmx; text: root.text; font: lbl.font }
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
        // a label longer than the place it is given ends with «…» instead of running over the edge
        Text { id: lbl; visible: root.text !== ""; text: root.text; elide: Text.ElideRight
               width: root.width > 0 ? root.width - 19 : implicitWidth; color: root.textColor; font.pixelSize: root.fontSize
               font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.toggled(!root.checked) }
}
