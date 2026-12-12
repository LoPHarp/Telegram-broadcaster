import QtQuick

// One picture/video tile; videos have no thumbnail — dark tile with a play button.
Rectangle {
    id: t
    property var att: ({})
    property real r: 6
    color: "#1E2A36"
    radius: r
    clip: true
    Image {
        anchors.fill: parent
        visible: t.att.kind === "photo"
        source: t.att.kind === "photo" ? t.att.url : ""
        fillMode: Image.PreserveAspectCrop
        sourceSize: Qt.size(480, 480)
        asynchronous: true
    }
    Rectangle {
        visible: t.att.kind === "video"
        anchors.centerIn: parent; width: Math.min(52, parent.width * 0.4); height: width; radius: width / 2
        color: "#99000000"; border.color: "#55FFFFFF"
        Icon { anchors.centerIn: parent; anchors.horizontalCenterOffset: 2; name: "play"; size: parent.width * 0.55; filled: true; color: "white" }
    }
    Text {
        visible: t.att.kind === "video"
        anchors.left: parent.left; anchors.bottom: parent.bottom; anchors.margins: 6
        text: t.att.name || ""; color: Theme.text2; font.pixelSize: 11; font.family: Theme.font
        width: parent.width - 12; elide: Text.ElideMiddle
    }
}
