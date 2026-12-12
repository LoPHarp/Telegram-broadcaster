import QtQuick
import QtQuick.Controls

Menu {
    id: m
    padding: 3
    scale: Theme.zoom; transformOrigin: Popup.TopLeft
    implicitWidth: 240
    background: Rectangle { implicitWidth: 240; color: Theme.panel; radius: Theme.radius; border.color: Theme.borderStrong }
    delegate: MenuItemX { }
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(100) } }
}
