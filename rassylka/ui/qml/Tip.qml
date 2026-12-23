import QtQuick
import QtQuick.Controls

ToolTip {
    id: tip
    property bool shown: false
    visible: shown && text !== ""
    delay: 450
    timeout: 8000
    padding: 6
    width: Math.min(implicitWidth, 340)
    x: parent ? (parent.width - width) / 2 : 0
    scale: Theme.zoom; transformOrigin: Popup.TopLeft
    contentItem: Text {
        text: tip.text; color: Theme.text; wrapMode: Text.WordWrap
        font.pixelSize: Theme.fs; font.family: Theme.font
    }
    background: Rectangle { color: Theme.panel; radius: Theme.radius; border.color: Theme.borderStrong }
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(120) } }
    exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: Theme.d(90) } }
}
