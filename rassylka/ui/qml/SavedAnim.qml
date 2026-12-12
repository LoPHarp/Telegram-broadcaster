import QtQuick

// Tiny looping illustration for the «Избранное» hint: menu → Saved Messages → the message appears.
Rectangle {
    id: root
    height: 120; radius: Theme.radius; color: Theme.bg; border.color: Theme.border; clip: true
    property real t: 0
    NumberAnimation on t { from: 0; to: 1; duration: 3600; loops: Animation.Infinite; running: Theme.anim }
    // sidebar menu
    Rectangle {
        x: root.t < 0.15 ? -120 : 0; width: 130; height: parent.height; color: Theme.panel
        Behavior on x { NumberAnimation { duration: 250 } }
        Column {
            x: 10; y: 12; spacing: 9
            Repeater {
                model: 4
                delegate: Row {
                    spacing: 8
                    Rectangle { width: 14; height: 14; radius: 3; color: index === 1 ? Theme.blue : "#3A3A42" }
                    Rectangle { width: index === 1 ? 70 : 54; height: 10; radius: 3; y: 2
                                color: index === 1 && root.t > 0.3 ? Theme.accentSoft : "#2E2E34"
                                Text { visible: index === 1; anchors.left: parent.left; anchors.leftMargin: 4; anchors.verticalCenter: parent.verticalCenter
                                       text: backend.s.saved_item; color: Theme.text; font.pixelSize: 9; font.family: Theme.font } }
                }
            }
        }
    }
    // the chat with the test message
    Rectangle {
        x: 140; y: 14; width: parent.width - 152; height: parent.height - 28; radius: 6; color: Theme.tgBg
        opacity: root.t > 0.45 ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 250 } }
        Rectangle { x: 8; y: root.t > 0.6 ? 10 : 40; width: parent.width - 30; height: 48; radius: 8; color: Theme.tgBubble
                    opacity: root.t > 0.6 ? 1 : 0
                    Behavior on y { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                    Behavior on opacity { NumberAnimation { duration: 300 } }
                    Rectangle { x: 6; y: 6; width: 36; height: 36; radius: 4; color: "#3B6E8F" }
                    Rectangle { x: 50; y: 10; width: parent.width - 62; height: 7; radius: 3; color: "#5A6573" }
                    Rectangle { x: 50; y: 24; width: (parent.width - 62) * 0.7; height: 7; radius: 3; color: "#5A6573" } }
    }
    // pointer
    Rectangle { width: 10; height: 10; radius: 5; color: "white"; opacity: 0.8
                x: root.t < 0.3 ? 120 : 60; y: root.t < 0.3 ? 90 : 37
                Behavior on x { NumberAnimation { duration: 400 } }
                Behavior on y { NumberAnimation { duration: 400 } } }
}
