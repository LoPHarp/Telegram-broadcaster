import QtQuick
import QtQuick.Shapes

// Publications flying to their new day over a calendar: the chat's picture leaves the old cell, an arc leads it to the
// new one, the cell lights up when it lands. While a proposed spread waits for «Применить», the arrows stay.
Item {
    id: root
    property var cellAt: function (iso, cid) { return null }   // → {x, y, w, h} in this item's coordinates, or null (not on the page)
    property var tick: null                       // anything that changes when the cells move: the arrows are laid anew
    property int most: 30                         // more would only be a cloud
    readonly property var sp: backend.spread
    property var arrows: []

    function mid(r) { return Qt.point(r.x + r.w / 2, r.y + r.h / 2) }
    function layArrows() {
        var out = []
        if (sp.active === true && visible) {
            for (var i = 0; i < sp.items.length && out.length < 14; ++i) {
                var it = sp.items[i]
                if (it.fromDate === it.toDate) continue
                var a = cellAt(it.fromDate, it.cid), b = cellAt(it.toDate, it.cid)
                if (a && b) out.push({ a: mid(a), b: mid(b) })
            }
        }
        arrows = out
    }
    onSpChanged: Qt.callLater(layArrows)
    onTickChanged: Qt.callLater(layArrows)
    onWidthChanged: Qt.callLater(layArrows)
    onHeightChanged: Qt.callLater(layArrows)
    onVisibleChanged: Qt.callLater(layArrows)

    ListModel { id: flying }
    Connections {
        target: backend
        function onRunsMoved(items) {
            if (!root.visible || !Theme.anim) return
            // a moment later: the list of moves has opened above and the calendar has taken its new size
            takeoff.items = items
            takeoff.restart()
        }
    }
    Timer {
        id: takeoff
        property var items: []
        interval: 90
        onTriggered: {
            flying.clear()
            var n = Math.min(items.length, root.most)
            for (var i = 0; i < n; ++i) {
                var it = items[i], a = root.cellAt(it.fromDate, it.cid), b = root.cellAt(it.toDate, it.cid)
                if (!a && !b) continue
                // from or to another month: it comes from the edge / leaves over the edge
                if (!a) a = { x: -40, y: b.y, w: 20, h: b.h }
                if (!b) b = { x: root.width + 20, y: a.y, w: 20, h: a.h }
                flying.append({ ax: a.x + a.w / 2, ay: a.y + a.h / 2, bx: b.x + b.w / 2, by: b.y + b.h / 2,
                                cx: b.x, cy: b.y, cw: b.w, ch: b.h, order: i, was: it.fromTime, now: it.toTime,
                                avatar: it.avatar || "", ini: it.initials || "?", tint: String(it.color || "#4A5568") })
            }
        }
    }

    Repeater {
        model: root.arrows
        Shape {
            id: sh
            readonly property point a: modelData.a
            readonly property point b: modelData.b
            readonly property real dx: b.x - a.x
            readonly property real dy: b.y - a.y
            readonly property point c: Qt.point((a.x + b.x) / 2 + dy * 0.16, (a.y + b.y) / 2 - Math.abs(dx) * 0.16 - 8)
            // direction at the end of the curve
            readonly property real ang: Math.atan2(b.y - c.y, b.x - c.x)
            property real shown: 0
            opacity: 0.75 * shown
            NumberAnimation on shown { from: 0; to: 1; duration: Theme.d(500) }
            preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: Theme.ok; strokeWidth: 1.6; fillColor: "transparent"; strokeStyle: ShapePath.DashLine; dashPattern: [4, 3]
                        startX: sh.a.x; startY: sh.a.y
                        PathQuad { x: sh.b.x; y: sh.b.y; controlX: sh.c.x; controlY: sh.c.y } }
            ShapePath { strokeColor: Theme.ok; strokeWidth: 1.8; fillColor: "transparent"
                        startX: sh.b.x - 9 * Math.cos(sh.ang - 0.5); startY: sh.b.y - 9 * Math.sin(sh.ang - 0.5)
                        PathLine { x: sh.b.x; y: sh.b.y }
                        PathLine { x: sh.b.x - 9 * Math.cos(sh.ang + 0.5); y: sh.b.y - 9 * Math.sin(sh.ang + 0.5) } }
        }
    }
    Repeater {
        model: flying
        Item {
            id: fl
            property real t: 0
            readonly property real lift: Math.max(34, Math.abs(model.bx - model.ax) * 0.22)
            // the new day lights up
            Rectangle { id: land; x: model.cx; y: model.cy; width: model.cw; height: model.ch; radius: 6; color: Theme.ok; opacity: 0 }
            Rectangle {
                id: chip
                x: model.ax + (model.bx - model.ax) * fl.t - width / 2
                y: model.ay + (model.by - model.ay) * fl.t - Math.sin(Math.PI * fl.t) * fl.lift - height / 2
                width: cr.implicitWidth + 12; height: 24; radius: 12
                color: Theme.panel; border.color: Theme.ok; border.width: 1.5
                opacity: 0
                Row { id: cr; anchors.centerIn: parent; spacing: 5
                    Avatar { size: 16; source: model.avatar; initials: model.ini.charAt(0); color: model.tint; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: fl.t < 0.55 ? model.was : model.now; color: fl.t < 0.55 ? Theme.text2 : Theme.text; font.pixelSize: Theme.fsSmall
                           font.family: Theme.mono; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter } }
            }
            SequentialAnimation {
                running: true
                PauseAnimation { duration: Theme.d(120 + model.order * Math.min(110, 1800 / Math.max(1, flying.count))) }
                NumberAnimation { target: chip; property: "opacity"; to: 1; duration: Theme.d(140) }
                NumberAnimation { target: fl; property: "t"; to: 1; duration: Theme.d(850); easing.type: Easing.InOutCubic }
                ParallelAnimation {
                    NumberAnimation { target: chip; property: "opacity"; to: 0; duration: Theme.d(260) }
                    SequentialAnimation {
                        NumberAnimation { target: land; property: "opacity"; to: 0.4; duration: Theme.d(120) }
                        NumberAnimation { target: land; property: "opacity"; to: 0; duration: Theme.d(600) } }
                }
            }
        }
    }
}
