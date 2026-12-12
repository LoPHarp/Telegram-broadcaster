import QtQuick

// Draggable divider between tool windows. Reports the size change while dragging and once on release.
Item {
    id: s
    property bool vertical: false      // true: horizontal line, drags up/down
    signal moved(real delta)
    signal released()
    width: vertical ? undefined : 5
    height: vertical ? 5 : undefined
    z: 20
    Rectangle { anchors.centerIn: parent; width: s.vertical ? parent.width : 1; height: s.vertical ? 1 : parent.height
                color: ma.pressed || ma.containsMouse ? Theme.accent : "transparent" }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: s.vertical ? Qt.SizeVerCursor : Qt.SizeHorCursor
        property real last: 0
        onPressed: (m) => last = s.vertical ? mapToItem(null, m.x, m.y).y : mapToItem(null, m.x, m.y).x
        onPositionChanged: (m) => {
            if (!pressed) return
            var p = s.vertical ? mapToItem(null, m.x, m.y).y : mapToItem(null, m.x, m.y).x
            s.moved((p - last) / Theme.zoom); last = p
        }
        onReleased: s.released()
    }
}
