import QtQuick

// A framed tool window with rounded corners (the panels float on a darker background, so they read apart).
Item {
    id: isl
    default property alias content: inner.data
    property real r: 6
    Item { id: inner; anchors.fill: parent }
    // paints the background colour over the content's square corners, outside the rounded frame
    Rectangle { anchors.fill: parent; anchors.margins: -2; radius: isl.r + 2; color: "transparent"
                border.width: 2; border.color: Theme.gap; z: 10 }
    Rectangle { anchors.fill: parent; radius: isl.r; color: "transparent"; border.color: Theme.islandBorder; z: 11 }
}
