import QtQuick

// Telegram message bubble: 10 px corners, 3 px at the bottom-left (the «tail» corner).
Rectangle {
    id: b
    default property alias content: col.data
    property string time: ""
    property bool ticks: false
    color: Theme.tgBubble
    topLeftRadius: 10; topRightRadius: 10; bottomRightRadius: 10; bottomLeftRadius: 3
    height: col.height + 22
    clip: true
    Column { id: col; width: parent.width; spacing: 0 }
    Row {
        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.rightMargin: 11; anchors.bottomMargin: 5
        spacing: 3
        Text { text: b.time; color: Theme.tgTime; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
        Icon { visible: b.ticks; name: "check"; size: 13; color: Theme.tgTime }
    }
}
