import QtQuick

// Letters over the whole window. «Готово» in the schedule sends one to every day it planned; a post that went out
// leaves for the account's picture at the top right. Takes no clicks.
Item {
    id: root
    property Item account: null                       // the account's picture in the menu bar
    property var cellAt: function (iso) { return null }   // → {item, x, y, w, h} of a day of the calendar, or null
    signal landed(string iso)

    // from: a point of this item; days: ISO dates, soonest first
    function plan(from, days) {
        if (!Theme.anim) return
        takeoff.from = from; takeoff.days = days
        takeoff.restart()
    }
    function send() {
        if (!Theme.anim || !account || flying.count > 12) return
        var b = account.mapToItem(root, account.width / 2, account.height / 2)
        flying.append({ ax: root.width / 2, ay: root.height - 70, bx: b.x, by: b.y, iso: "", wait: 0 })
    }
    // a moment later: the calendar has opened and its cells have taken their size
    Timer {
        id: takeoff
        property point from
        property var days: []
        interval: 160
        onTriggered: {
            var n = 0
            for (var i = 0; i < days.length && n < 14; ++i) {
                var c = root.cellAt(days[i])
                if (!c) continue
                var b = c.item.mapToItem(root, c.x + c.w / 2, c.y + c.h / 2)
                flying.append({ ax: from.x, ay: from.y, bx: b.x, by: b.y, iso: days[i], wait: n * 110 })
                n += 1
            }
        }
    }
    ListModel { id: flying }
    // finished letters go all at once: removing one would shift the others' numbers in flight
    property int down: 0
    function finished(iso) {
        if (iso === "") pulse.restart()
        else landed(iso)
        down += 1
        if (down >= flying.count) { down = 0; Qt.callLater(function () { if (root.down === 0) flying.clear() }) }
    }

    Repeater {
        model: flying
        Item {
            id: fl
            required property var model
            property real t: 0
            readonly property bool up: model.iso === ""
            // a swing: first aside and up, then down into the cell (or straight up to the account)
            readonly property real cx: up ? model.ax + (model.bx - model.ax) * 0.25 : (model.ax + model.bx) / 2 + 60
            readonly property real cy: up ? model.ay - (model.ay - model.by) * 0.25 : Math.max(30, Math.min(model.ay, model.by) - 190)
            function px(k) { return (1 - k) * (1 - k) * model.ax + 2 * (1 - k) * k * cx + k * k * model.bx }
            function py(k) { return (1 - k) * (1 - k) * model.ay + 2 * (1 - k) * k * cy + k * k * model.by }
            visible: false
            // the trail
            Repeater {
                model: 6
                Rectangle {
                    readonly property real k: Math.max(0, fl.t - 0.035 * (index + 1))
                    width: 7 - index; height: width; radius: width / 2; color: Theme.info
                    opacity: fl.t < 0.02 || fl.t > 0.985 ? 0 : 0.55 - index * 0.08
                    x: fl.px(k) - width / 2; y: fl.py(k) - height / 2
                }
            }
            Envelope {
                id: env
                line: Theme.accent
                x: fl.px(fl.t) - width / 2; y: fl.py(fl.t) - height / 2
                scale: 0.5 + 0.9 * Math.sin(Math.PI * Math.min(1, fl.t * 0.86 + 0.14))
                rotation: Math.max(-28, Math.min(28, (fl.px(Math.min(1, fl.t + 0.04)) - fl.px(fl.t)) * 0.7))
            }
            SequentialAnimation {
                running: true
                PauseAnimation { duration: fl.model.wait }
                PropertyAction { target: fl; property: "visible"; value: true }
                NumberAnimation { target: fl; property: "t"; to: 1; duration: fl.up ? 950 : 900; easing.type: fl.up ? Easing.InCubic : Easing.InOutQuad }
                NumberAnimation { target: env; property: "opacity"; to: 0; duration: 120 }
                PropertyAction { target: fl; property: "visible"; value: false }
                ScriptAction { script: root.finished(fl.model.iso) }
            }
        }
    }
    // the account's picture answers with a ring
    Rectangle {
        id: ring
        property real k: 1
        readonly property point at: root.account && k < 1 ? root.account.mapToItem(root, root.account.width / 2, root.account.height / 2) : Qt.point(0, 0)
        width: 20 + 34 * k; height: width; radius: width / 2; x: at.x - width / 2; y: at.y - height / 2
        color: "transparent"; border.color: Theme.info; border.width: 2; opacity: 1 - k; visible: k < 1
        NumberAnimation { id: pulse; target: ring; property: "k"; from: 0; to: 1; duration: 650; easing.type: Easing.OutCubic }
    }
}
