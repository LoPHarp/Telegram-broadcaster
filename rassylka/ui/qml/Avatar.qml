import QtQuick

// Square chat avatar with 3 px corners (the picture is pre-cut in Python); until it loads —
// a coloured square with initials, like Telegram.
Item {
    id: root
    property string source: ""
    property string initials: "?"
    property color color: "#4A5568"
    property real size: 24
    property bool dim: false          // disabled channel: grey square
    width: size; height: size

    Rectangle {
        anchors.fill: parent; radius: Theme.radius
        color: root.dim ? Theme.borderStrong : root.color
        visible: img.status !== Image.Ready
        Text { anchors.centerIn: parent; text: root.initials; color: root.dim ? Theme.text2 : "white"
               font.pixelSize: Math.max(9, Math.round(root.size * 0.42)); font.weight: Font.DemiBold; font.family: Theme.font }
    }
    Image {
        id: img
        anchors.fill: parent
        source: root.source
        sourceSize: Qt.size(root.size * 2, root.size * 2)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        cache: false
        smooth: true
        opacity: status === Image.Ready ? (root.dim ? 0.45 : 1) : 0
    }
}
