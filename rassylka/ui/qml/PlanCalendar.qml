import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Step «Расписание»: a big month where days are picked (click / Ctrl / Shift) and coloured:
// busy (other chats already post a lot), free, advised; picked days carry the accent frame.
Rectangle {
    id: root
    color: Theme.panel
    property bool spreadButton: false      // «Раскидать автоматически» in the header (other layouts have it above)
    readonly property var cal: backend.planCalendar
    readonly property var cells: cal.cells || []
    readonly property color busyC: Theme.error
    readonly property color freeC: Theme.info
    readonly property color advisedC: Theme.ok

    // one post in a day: the chat's picture, the time, the name
    component PostLine: Row {
        id: pl
        property var it: ({})
        property color tone: Theme.text
        property bool strike: false
        property bool strong: false
        height: 15; spacing: 4
        Avatar { size: 13; source: pl.it.avatar || ""; initials: (pl.it.initials || "?").charAt(0); color: pl.it.color || "#4A5568"; anchors.verticalCenter: parent.verticalCenter }
        Text { width: pl.width - 17; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: pl.it.time + " " + pl.it.channel; color: pl.tone
               font.pixelSize: 10; font.family: Theme.font; font.strikeout: pl.strike; font.weight: pl.strong ? Font.DemiBold : Font.Normal }
    }
    function tint(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
    function stateColor(st) { return st === "busy" ? busyC : st === "advised" ? advisedC : st === "free" ? freeC : Theme.text3 }

    ColumnLayout {
        anchors.fill: parent; anchors.margins: 14
        spacing: 10
        // header: month and arrows
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            Text { text: backend.s.plan_title; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold; font.family: Theme.font }
            Btn { visible: root.spreadButton && !backend.spread.active; Layout.leftMargin: 8; icon: "dice"; text: backend.s.spread_btn; implicitHeight: 26
                  tip: backend.s.spread_btn_tip; onClicked: backend.startSpread() }
            Item { Layout.fillWidth: true }
            IconBtn { icon: "left"; size: 28; iconSize: 14; onClicked: backend.planCalendarShift(-1) }
            Text { text: root.cal.title || ""; color: Theme.text; font.pixelSize: 14; font.family: Theme.font
                   horizontalAlignment: Text.AlignHCenter; Layout.preferredWidth: 140 }
            IconBtn { icon: "right"; size: 28; iconSize: 14; onClicked: backend.planCalendarShift(1) }
        }
        // weekday names
        Row {
            Layout.fillWidth: true
            Repeater {
                model: backend.s.wd_short.split(",")
                Text { width: grid.width / 7; horizontalAlignment: Text.AlignHCenter; text: modelData
                       color: index >= 5 ? Theme.text2 : Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            }
        }
        Grid {
            id: grid
            Layout.fillWidth: true; Layout.fillHeight: true
            columns: 7
            readonly property real cw: width / 7
            readonly property real ch: height / 6
            Repeater {
                model: root.cells
                Item {
                    id: cell
                    readonly property var c: modelData
                    // posts of the chosen chats first, then the others (paler); what does not fit is counted
                    readonly property var rows: c.items.filter(function (it) { return it.mine }).concat(c.items.filter(function (it) { return !it.mine }))
                    readonly property var drafts: c.draft || []
                    readonly property int slots: Math.max(0, Math.floor((grid.ch - 36) / 16))
                    readonly property int total: rows.length + drafts.length
                    readonly property int fit: total <= slots ? slots : Math.max(0, slots - 1)     // the last line says «ещё N»
                    readonly property int nDraft: Math.min(drafts.length, fit)
                    readonly property int nRows: Math.min(rows.length, fit - nDraft)
                    readonly property bool pickable: c.state !== "past" && c.state !== "blocked" && root.cal.canPick === true
                    width: grid.cw; height: grid.ch
                    Rectangle {
                        anchors.fill: parent; anchors.margins: 3
                        radius: 6
                        opacity: cell.c.inMonth || cell.c.picked ? 1 : 0.6
                        color: !cell.c.inMonth && !cell.c.picked ? Theme.outMonth
                             : cell.c.picked ? (cellMa.containsMouse ? Theme.accent : root.tint(Theme.accent, Theme.light ? 0.9 : 0.72))
                             : cell.c.window ? root.tint(Theme.accent, cellMa.containsMouse ? 0.32 : 0.2)
                             : cell.c.state === "past" || cell.c.state === "blocked" ? "transparent"
                             : cell.c.state === "free" ? (cellMa.containsMouse ? Theme.hover : Theme.bg)
                             : root.tint(root.stateColor(cell.c.state), cellMa.containsMouse ? 0.22 : 0.12)
                        Behavior on color { ColorAnimation { duration: Theme.d(120) } }
                        // colour only where it says something: an ordinary free day has a quiet frame
                        border.width: 1
                        border.color: cell.c.picked ? "transparent"
                                    : cell.c.window ? root.tint(Theme.accent, 0.75)
                                    : cell.c.state === "past" || cell.c.state === "blocked" ? Theme.lineInner
                                    : cell.c.state === "free" ? (cellMa.containsMouse ? Theme.info : Theme.border)
                                    : root.tint(root.stateColor(cell.c.state), cellMa.containsMouse ? 1 : 0.7)
                        // today: a square frame around the number, the number bold
                        Rectangle { visible: cell.c.today; anchors.centerIn: num; width: 26; height: 21; radius: 3
                                    color: "transparent"; border.color: num.color; border.width: 2 }
                        Text {
                            id: num
                            x: cell.c.today ? 5 : 8; y: grid.ch < 52 ? (parent.height - height) / 2 : 6
                            width: cell.c.today ? 26 : implicitWidth; horizontalAlignment: Text.AlignHCenter
                            text: cell.c.day
                            color: cell.c.picked ? "white" : cell.c.state === "past" || cell.c.state === "blocked" || !cell.c.inMonth ? Theme.text3 : Theme.text
                            font.pixelSize: 13; font.weight: cell.c.today ? Font.Bold : Font.Normal; font.family: Theme.font
                            font.strikeout: cell.c.state === "blocked"
                        }
                        // picked: a check mark, as in every list
                        Icon { visible: cell.c.picked; anchors.right: parent.right; anchors.top: parent.top
                               anchors.margins: grid.ch < 52 ? (parent.height - 14) / 2 : 7
                               name: "check"; size: 14; stroke: 2.6; color: "white" }
                        // low window: only the pictures of the chats
                        Row {
                            visible: grid.ch < 52
                            anchors.right: parent.right; anchors.rightMargin: cell.c.picked ? 27 : 8
                            anchors.verticalCenter: parent.verticalCenter; spacing: 3
                            readonly property int room: Math.max(0, Math.floor((grid.cw - (cell.c.picked ? 66 : 42)) / 17))
                            readonly property var faces: cell.drafts.concat(cell.rows.filter(function (it) { return !it.ghost }))
                            Repeater { model: parent.faces.slice(0, parent.room)
                                       Avatar { size: 14; source: modelData.avatar || ""; initials: (modelData.initials || "?").charAt(0); color: modelData.color || "#4A5568"
                                                opacity: modelData.mine === false ? 0.55 : 1
                                                Rectangle { visible: index < cell.drafts.length; anchors.fill: parent; anchors.margins: -2; radius: 4; color: "transparent"; border.color: Theme.ok; border.width: 1.5 } } }
                            Text { visible: parent.faces.length > parent.room; text: "+" + (parent.faces.length - parent.room); font.pixelSize: 10; font.family: Theme.font
                                   anchors.verticalCenter: parent.verticalCenter; color: cell.c.state === "busy" ? Theme.errorText : Theme.text2 }
                        }
                        Column {
                            visible: grid.ch >= 52
                            x: 8; anchors.bottom: parent.bottom; anchors.bottomMargin: 6; width: parent.width - 14
                            spacing: 1
                            Repeater {
                                model: cell.rows.slice(0, cell.nRows)
                                PostLine { it: modelData; width: parent.width; opacity: modelData.ghost ? 0.4 : modelData.mine ? 1 : 0.65
                                           strike: modelData.ghost === true
                                           tone: modelData.status === "sent" && !cell.c.picked ? Theme.sent : modelData.status === "error" ? Theme.errorText : cell.c.picked ? "white" : Theme.text }
                            }
                            // where the proposed auto-spread puts posts
                            Repeater {
                                model: cell.drafts.slice(0, cell.nDraft)
                                PostLine { it: modelData; width: parent.width; tone: Theme.ok; strong: true }
                            }
                            // room for one line only: whose posts these are says more than their number
                            Row {
                                id: few
                                visible: cell.nRows + cell.nDraft === 0 && cell.total > 0
                                spacing: 3
                                readonly property int room: Math.max(1, Math.floor((grid.cw - 40) / 18))
                                readonly property var faces: cell.drafts.concat(cell.rows)
                                Repeater { model: few.visible ? few.faces.slice(0, few.room) : []
                                           Avatar { size: 15; source: modelData.avatar || ""; initials: (modelData.initials || "?").charAt(0); color: modelData.color || "#4A5568"
                                                    opacity: modelData.ghost ? 0.4 : modelData.mine === false ? 0.55 : 1 } }
                                Text { visible: few.faces.length > few.room; text: "+" + (few.faces.length - few.room); font.pixelSize: 10; font.family: Theme.font
                                       anchors.verticalCenter: parent.verticalCenter; color: cell.c.picked ? "#DCE7FF" : Theme.text2 }
                            }
                            Text { visible: !few.visible && cell.total > cell.nRows + cell.nDraft && cell.slots > 0; width: parent.width; elide: Text.ElideRight
                                   text: Theme.tr("plan_more", [cell.total - cell.nRows - cell.nDraft])
                                   color: cell.c.picked ? "#DCE7FF" : cell.c.state === "busy" ? Theme.errorText : Theme.text2; font.pixelSize: 10; font.family: Theme.font }
                            Text { visible: cell.c.state === "advised" && !cell.c.picked && cell.total === 0; text: backend.s.plan_legend_advised
                                   color: Theme.ok; font.pixelSize: 10; font.family: Theme.font }
                        }
                    }
                    MouseArea {
                        id: cellMa
                        anchors.fill: parent; hoverEnabled: true
                        cursorShape: cell.pickable ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: (m) => {
                            if (!cell.pickable) return
                            var mod = (m.modifiers & Qt.ShiftModifier) ? "shift" : (m.modifiers & Qt.ControlModifier) ? "ctrl" : ""
                            backend.pickDay(cell.c.date, mod)
                        }
                    }
                    Tip {
                        shown: cellMa.containsMouse && (cell.c.items.length > 0 || (cell.c.draft || []).length > 0)
                        text: cell.c.items.map(function (it) { return it.time + "  " + it.channel }).concat(
                              (cell.c.draft || []).map(function (it) { return "+ " + it.time + "  " + it.channel })).join("\n")
                    }
                }
            }
        }
        // legend
        Flow {
            Layout.fillWidth: true; spacing: 14
            Repeater {
                model: [{ t: backend.s.plan_legend_picked, c: Theme.accent, k: "picked" }]
                       .concat(root.cal.datesMode ? [] : [{ t: backend.s.plan_legend_window, c: Theme.accent, k: "window" }])
                       .concat([
                        { t: backend.s.plan_legend_advised, c: root.advisedC }, { t: backend.s.plan_legend_free, c: root.freeC, k: "free" },
                        { t: backend.s.plan_legend_busy, c: root.busyC }, { t: backend.s.plan_legend_blocked, c: Theme.text3, k: "off" }])
                Row {
                    spacing: 6
                    Rectangle { width: 14; height: 14; radius: 3; anchors.verticalCenter: parent.verticalCenter
                                color: modelData.k === "picked" ? modelData.c : modelData.k === "window" ? root.tint(modelData.c, 0.2)
                                     : modelData.k === "off" ? "transparent" : modelData.k === "free" ? Theme.bg : root.tint(modelData.c, 0.2)
                                border.color: modelData.k === "free" ? Theme.borderStrong : modelData.c; border.width: 1
                                Icon { visible: modelData.k === "picked"; anchors.centerIn: parent; name: "check"; size: 10; stroke: 2.6; color: "white" }
                                Rectangle { visible: modelData.k === "off"; anchors.centerIn: parent; width: 8; height: 1.5; color: modelData.c } }
                    Text { text: modelData.t; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                           anchors.verticalCenter: parent.verticalCenter }
                }
            }
            InfoTip { size: 14; text: backend.s.plan_busy_i }
        }
        Text { visible: !backend.spread.active; Layout.fillWidth: true; wrapMode: Text.WordWrap; text: backend.s.pick_hint; color: Theme.text3
               font.pixelSize: Theme.fsSmall; font.family: Theme.font }
    }
    // what the auto-spread moves where
    MoveFlight {
        anchors.fill: parent
        tick: root.cells
        cellAt: function (iso) {
            for (var i = 0; i < root.cells.length; ++i) if (root.cells[i].date === iso) {
                var p = grid.mapToItem(root, (i % 7) * grid.cw, Math.floor(i / 7) * grid.ch)
                return { x: p.x + 3, y: p.y + 3, w: grid.cw - 6, h: grid.ch - 6 }
            }
            return null
        }
    }
    // every chat has its own schedule and none is open
    Rectangle {
        visible: root.cal.canPick === false
        anchors.centerIn: parent; width: Math.min(420, parent.width - 40); height: needT.implicitHeight + 28
        radius: Theme.radius; color: Theme.panelHeader; border.color: Theme.borderStrong
        Text { id: needT; anchors.centerIn: parent; width: parent.width - 28; wrapMode: Text.WordWrap
               horizontalAlignment: Text.AlignHCenter; text: backend.s.plan_need_chat; color: Theme.text
               font.pixelSize: Theme.fs; font.family: Theme.font }
    }
}
