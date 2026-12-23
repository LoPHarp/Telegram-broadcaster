import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Неделя × чаты»: a row for every chat, a column for every day; a post is a pill that can be dragged to another day.
Item {
    id: root
    property string weekStart: ""                  // Monday, YYYY-MM-DD
    property int selRun: 0
    property int selChat: 0
    signal runPicked(var run)
    signal chatPicked(int cid)
    readonly property real nameW: 210
    readonly property real dayW: (width - nameW) / 7
    readonly property string todayIso: Qt.formatDate(new Date(), "yyyy-MM-dd")
    readonly property var days: {
        var out = [], d = new Date(weekStart + "T12:00:00")
        var wd = backend.s.wd_short.split(",")
        for (var i = 0; i < 7; ++i) {
            var x = new Date(d.getTime() + i * 86400000)
            out.push({ iso: Qt.formatDate(x, "yyyy-MM-dd"), wd: wd[i], num: x.getDate() })
        }
        return out
    }
    // runs of the week by «chat|day»
    readonly property var byCell: {
        backend.journalWatch; backend.channelsWatch; backend.spreadWatch
        var m = {}, rs = backend.periodRuns(weekStart, 7)
        for (var i = 0; i < rs.length; ++i) {
            var k = rs[i].cid + "|" + rs[i].dayIso
            if (!m[k]) m[k] = []
            m[k].push(rs[i])
        }
        for (var key in m) m[key].sort(function (a, b) { return a.time < b.time ? -1 : 1 })
        return m
    }
    readonly property var draft: backend.spread.active ? backend.spread.items : []
    function runsAt(cid, day) { return byCell[cid + "|" + day] || [] }
    function draftAt(cid, day) { return draft.filter(function (x) { return x.cid === cid && x.toDate === day }) }
    function isMoved(runId) { return draft.some(function (x) { return x.runId === runId }) }
    function runById(id) { for (var k in byCell) for (var i = 0; i < byCell[k].length; ++i) if (byCell[k][i].id === id) return byCell[k][i]; return null }
    property int dragCid: 0
    property string dragDay: ""
    property int rowsShown: 0

    Rectangle { anchors.fill: parent; color: Theme.panel; radius: 10; border.color: Theme.islandBorder }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 1; spacing: 0
        // day heads
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: Math.round(46 * Theme.grow); color: Theme.panelHeader; radius: 9
            Rectangle { width: parent.width; height: 10; anchors.bottom: parent.bottom; color: parent.color }
            Row {
                anchors.fill: parent
                Item { width: root.nameW; height: parent.height
                       Field { x: 10; width: parent.width - 20; anchors.verticalCenter: parent.verticalCenter; icon: "search"
                               placeholderText: backend.s.search + " · " + root.rowsShown; onTextChanged: backend.setSearch(text); onVisibleChanged: if (!visible) text = "" } }
                Repeater {
                    model: root.days
                    Item {
                        width: root.dayW; height: parent.height
                        readonly property bool today: modelData.iso === root.todayIso
                        Column { anchors.centerIn: parent; spacing: 0
                            Text { anchors.horizontalCenter: parent.horizontalCenter; text: modelData.wd; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                            Text { id: dn; anchors.horizontalCenter: parent.horizontalCenter; text: modelData.num; font.pixelSize: Theme.fsText + 1; font.family: Theme.font
                                   font.weight: parent.parent.today ? Font.Bold : Font.DemiBold; color: Theme.text
                                   Rectangle { visible: dn.parent.parent.today; anchors.centerIn: parent; width: 28; height: 21; radius: 3; color: "transparent"
                                               border.color: Theme.text; border.width: 2 } } }
                    }
                }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
        }
        ListView {
            id: list
            Layout.fillWidth: true; Layout.fillHeight: true
            clip: true; model: backend.channelModel; boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { width: 6 }
            onCountChanged: root.rowsShown = count
            Component.onCompleted: root.rowsShown = count
            delegate: Item {
                id: row
                readonly property int cid: model.id
                width: list.width
                height: Math.max(Math.round(58 * Theme.grow), cellsRow.maxH)
                z: root.dragCid === cid ? 20 : 0
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.lineInner }
                Rectangle { anchors.fill: parent; visible: root.selChat === row.cid; color: Theme.accentSoft; opacity: 0.35 }
                // the chat
                Item {
                    width: root.nameW; height: parent.height
                    Rectangle { anchors.fill: parent; color: nameMa.containsMouse ? Theme.rowHover : "transparent" }
                    Row { x: 12; width: parent.width - 20; anchors.verticalCenter: parent.verticalCenter; spacing: 9
                        Avatar { size: 30; source: model.avatar; initials: model.initials; color: model.color; dim: !model.enabled
                                 anchors.verticalCenter: parent.verticalCenter }
                        Column { width: parent.width - 66; anchors.verticalCenter: parent.verticalCenter
                            Text { width: parent.width; elide: Text.ElideRight; text: model.title; color: model.enabled ? Theme.text : Theme.text2
                                   font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
                            Text { width: parent.width; elide: Text.ElideRight; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                                   text: model.subKind === "error" ? (model.errorText || model.sub) : (model.own ? backend.s.label_own : backend.s.label_shared) + " · " + model.schedText
                                   color: model.subKind === "error" ? Theme.errorText : Theme.text2 } }
                        Toggle { anchors.verticalCenter: parent.verticalCenter; checked: model.enabled; onToggled: (v) => backend.setChannelEnabled(model.id, v) }
                    }
                    MouseArea { id: nameMa; anchors.fill: parent; hoverEnabled: true; z: -1; cursorShape: Qt.PointingHandCursor; onClicked: root.chatPicked(row.cid) }
                }
                Row {
                    id: cellsRow
                    x: root.nameW
                    property real maxH: 0
                    Repeater {
                        model: root.days
                        Item {
                            id: cell
                            readonly property string day: modelData.iso
                            readonly property var runs: root.runsAt(row.cid, day)
                            readonly property var drafts: root.draftAt(row.cid, day)
                            width: root.dayW; height: row.height
                            z: root.dragCid === row.cid && root.dragDay === day ? 30 : 0
                            readonly property real want: 10 + (runs.length + drafts.length) * 26
                            onWantChanged: cellsRow.recalc()
                            Component.onCompleted: cellsRow.recalc()
                            Rectangle { anchors.fill: parent; color: modelData.iso === root.todayIso ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.07) : "transparent"
                                        border.width: drop.containsDrag ? 2 : 0; border.color: Theme.accent }
                            Rectangle { x: parent.width - 1; width: 1; height: parent.height; color: Theme.lineInner }
                            DropArea {
                                id: drop; anchors.fill: parent
                                onDropped: (d) => { var s = d.source
                                    if (s && s.runId !== undefined && s.cid === row.cid && s.day !== cell.day) Qt.callLater(backend.moveRunToDay, s.runId, cell.day) }   // later: the move rebuilds the cell under the hand
                            }
                            Column {
                                anchors.fill: parent; anchors.margins: 4; spacing: 3
                                Repeater {
                                    model: cell.runs
                                    delegate: Rectangle {
                                        id: pill
                                        readonly property var r: modelData
                                        readonly property int runId: r.id
                                        readonly property int cid: r.cid
                                        readonly property string day: r.dayIso
                                        readonly property bool movable: r.future && r.status === "planned"
                                        readonly property color tone: r.status === "error" ? Theme.error : (r.status === "sent" || r.status === "sent_late") ? Theme.ok
                                                                    : r.status === "skipped" ? Theme.text3 : Theme.accent
                                        width: cell.width - 8; height: 23; radius: 6
                                        color: Qt.rgba(tone.r, tone.g, tone.b, root.selRun === r.id ? 0.42 : 0.2)
                                        border.color: root.selRun === r.id ? Theme.text : Qt.rgba(tone.r, tone.g, tone.b, 0.9); border.width: root.selRun === r.id ? 2 : 1
                                        opacity: root.isMoved(r.id) ? 0.4 : 1
                                        Drag.active: dh.active
                                        Drag.source: pill
                                        Drag.hotSpot: Qt.point(width / 2, height / 2)
                                        Row { anchors.centerIn: parent; spacing: 5
                                            Icon { visible: r.status !== "planned" && r.status !== "skipped"; name: r.status === "error" ? "warn" : "check"; size: 11; stroke: 2.4
                                                   color: pill.tone; anchors.verticalCenter: parent.verticalCenter }
                                            Text { text: r.time; color: Theme.text; font.pixelSize: Theme.fsSmall; font.family: Theme.mono
                                                   font.strikeout: root.isMoved(r.id); anchors.verticalCenter: parent.verticalCenter } }
                                        TapHandler { onTapped: root.runPicked(pill.r) }
                                        DragHandler {
                                            id: dh
                                            enabled: pill.movable; target: pill
                                            onActiveChanged: {
                                                if (active) { root.dragCid = row.cid; root.dragDay = cell.day }
                                                else { pill.Drag.drop(); root.dragCid = 0; root.dragDay = ""; pill.x = 0; pill.y = 0 }
                                            }
                                        }
                                        HoverHandler { id: ph; cursorShape: pill.movable ? Qt.OpenHandCursor : Qt.ArrowCursor }
                                        Tip { shown: ph.hovered && !dh.active; text: r.when + " · " + r.statusText }
                                    }
                                }
                                Repeater {
                                    model: cell.drafts
                                    delegate: Rectangle {
                                        width: cell.width - 8; height: 23; radius: 6; color: "transparent"
                                        border.color: Theme.accent; border.width: 1.5
                                        Text { anchors.centerIn: parent; text: "+ " + modelData.toTime; color: Theme.accent; font.italic: true
                                               font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
                                    }
                                }
                            }
                        }
                    }
                    function recalc() {
                        var m = 0
                        for (var i = 0; i < children.length; ++i) if (children[i].want !== undefined) m = Math.max(m, children[i].want)
                        maxH = m
                    }
                }
            }
            Text { visible: list.count === 0; anchors.centerIn: parent; text: backend.s.no_channels; color: Theme.text2
                   font.pixelSize: Theme.fs; font.family: Theme.font }
        }
    }
    // what the auto-spread moves where
    MoveFlight {
        anchors.fill: parent; z: 40; clip: true
        tick: [root.days, list.contentY, list.count, list.y]
        cellAt: function (iso, cid) {
            var col = -1, top = list.mapToItem(root, 0, 0).y
            for (var i = 0; i < root.days.length; ++i) if (root.days[i].iso === iso) col = i
            if (col < 0) return null
            for (var k = 0; k < list.count; ++k) {
                var it = list.itemAtIndex(k)
                if (it && it.cid === cid) return { x: root.nameW + col * root.dayW + 3, y: top + it.y - list.contentY + 3, w: root.dayW - 6, h: it.height - 6 }
            }
            return null
        }
    }
}
