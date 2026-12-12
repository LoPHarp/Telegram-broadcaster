import QtQuick
import QtQuick.Controls

// Small «i» with an explanation popup.
Item {
    id: root
    property string text: ""
    property Component extra: null
    property real size: 14
    width: size; height: size

    Rectangle {
        anchors.fill: parent; radius: width / 2
        color: "transparent"
        border.color: ma.containsMouse || pop.opened ? Theme.infoLight : Theme.info
        Text { anchors.centerIn: parent; text: "i"; color: ma.containsMouse || pop.opened ? Theme.infoLight : Theme.info
               font.pixelSize: root.size * 0.7; font.bold: true; font.family: Theme.font }
    }
    MouseArea {
        id: ma; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
        onEntered: openTimer.start()
        onExited: { openTimer.stop(); closeTimer.start() }
        onClicked: pop.opened ? pop.close() : pop.open()
    }
    Timer { id: openTimer; interval: 250; onTriggered: pop.open() }
    Timer { id: closeTimer; interval: 250; onTriggered: if (!popHover.hovered) pop.close() }

    Popup {
        id: pop
        y: root.height + 6
        x: Math.min(0, -width / 2 + root.width / 2)
        width: Math.min(340, Math.max(220, txt.implicitWidth + 24))
        padding: 10
        scale: Theme.zoom; transformOrigin: Popup.TopLeft
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        background: Rectangle { color: Theme.panel; radius: Theme.radius; border.color: Theme.borderStrong }
        enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(150) } }
        exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.d(100) } }
        contentItem: Column {
            spacing: 8
            HoverHandler { id: popHover; onHoveredChanged: if (!hovered && !ma.containsMouse) closeTimer.start() }
            Loader { active: root.extra !== null && pop.opened; sourceComponent: root.extra; width: parent.width }
            Text {
                id: txt; width: pop.width - 20; text: root.text; wrapMode: Text.WordWrap
                color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; lineHeight: 1.15
            }
        }
    }
}
