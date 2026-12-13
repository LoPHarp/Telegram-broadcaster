import QtQuick
import QtQuick.Controls

// 30 px IDE tab strip: «Общий вариант», open channels, tool tabs (Settings, Account, Calendar).
Rectangle {
    id: root
    implicitHeight: 30
    color: Theme.panel
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
    ListView {
        id: lv
        anchors.fill: parent
        orientation: ListView.Horizontal
        model: backend.tabs
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        interactive: contentWidth > width
        delegate: Item {
            id: tab
            readonly property bool cur: backend.activeTab === modelData.key
            width: Math.min(row.implicitWidth + 24 + (modelData.closable ? 2 : 0), 240); height: lv.height
            Rectangle { anchors.fill: parent; color: tabMa.containsMouse && !tab.cur ? Theme.hover : "transparent" }
            Row {
                id: row
                x: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                Text {
                    text: modelData.title; color: tab.cur ? Theme.selText : Theme.text2
                    font.pixelSize: Theme.fs; font.family: Theme.font; elide: Text.ElideRight
                    width: Math.min(implicitWidth, 190); anchors.verticalCenter: parent.verticalCenter
                }
                Item {
                    visible: modelData.closable && (tab.cur || tabMa.containsMouse)
                    width: 14; height: 14; anchors.verticalCenter: parent.verticalCenter
                    Rectangle { anchors.fill: parent; radius: Theme.radiusSmall; color: xMa.containsMouse ? Theme.borderStrong : "transparent" }
                    Icon { anchors.centerIn: parent; name: "close"; size: 11; stroke: 2.2; color: Theme.text2 }
                    MouseArea { id: xMa; anchors.fill: parent; hoverEnabled: true; onClicked: backend.closeTab(modelData.key) }
                }
                Item { visible: modelData.closable && !(tab.cur || tabMa.containsMouse); width: 14; height: 14 }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; color: Theme.accent; visible: tab.cur }
            MouseArea {
                id: tabMa; anchors.fill: parent; z: -1; hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                onClicked: (m) => { if (m.button === Qt.MiddleButton) backend.closeTab(modelData.key); else backend.activateTab(modelData.key) }
            }
        }
    }
}
