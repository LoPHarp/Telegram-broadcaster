import QtQuick
import QtQuick.Controls

Popup {
    id: d
    modal: true
    focus: true
    parent: Overlay.overlay
    anchors.centerIn: parent
    padding: 0
    scale: Theme.zoom
    closePolicy: Popup.CloseOnEscape
    Overlay.modal: Rectangle { color: "#80000000" }
    background: Rectangle { color: Theme.panel; radius: Theme.radius; border.color: Theme.borderStrong }
    enter: Transition { ParallelAnimation {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(150) }
        NumberAnimation { property: "scale"; from: Theme.zoom * (Theme.anim ? 0.98 : 1); to: Theme.zoom; duration: Theme.d(150); easing.type: Easing.OutCubic } } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.d(110) } }
}
