import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Step «Расписание»: a big month where days are picked (click / Ctrl / Shift) and coloured:
// busy (other chats already post a lot), free, advised; picked days carry the accent frame.
Rectangle {
    id: root
    color: Theme.panel
    readonly property var cal: backend.planCalendar
    readonly property var cells: cal.cells || []
    readonly property color busyC: Theme.error
    readonly property color freeC: Theme.info
    readonly property color advisedC: Theme.ok

    function tint(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
    function stateColor(st) { return st === "busy" ? busyC : st === "advised" ? advisedC : st === "free" ? freeC : Theme.text3 }

    ColumnLayout {
        anchors.fill: parent; anchors.margins: 14
        spacing: 10
        // header: month and arrows
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            Text { text: backend.s.plan_title; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold; font.family: Theme.font }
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
                    readonly property var mineItems: c.items.filter(function (it) { return it.mine })
                    readonly property int slots: Math.max(0, Math.floor((grid.ch - 40) / 14))
                    readonly property bool pickable: c.state !== "past" && c.state !== "blocked" && root.cal.canPick === true
                    width: grid.cw; height: grid.ch
                    Rectangle {
                        anchors.fill: parent; anchors.margins: 3
                        radius: Theme.radius
                        opacity: cell.c.inMonth || cell.c.picked ? 1 : 0.6
                        color: !cell.c.inMonth && !cell.c.picked ? Theme.outMonth
                             : cell.c.picked ? root.tint(Theme.accent, 0.55)
                             : cell.c.window ? root.tint(Theme.accent, cellMa.containsMouse ? 0.32 : 0.24)
                             : cell.c.state === "past" || cell.c.state === "blocked" ? "transparent"
                             : root.tint(root.stateColor(cell.c.state), cellMa.containsMouse ? 0.22 : 0.12)
                        // clear frames: every day is a box you can see at once
                        border.width: cell.c.picked || cellMa.containsMouse && cell.pickable ? 2 : 1.5
                        border.color: cell.c.picked ? Theme.text
                                    : cell.c.window ? Theme.accent
                                    : cell.c.today ? Theme.text2
                                    : cell.c.state === "past" || cell.c.state === "blocked" ? Theme.borderStrong
                                    : root.tint(root.stateColor(cell.c.state), cellMa.containsMouse ? 1 : 0.8)
                        Rectangle { visible: cell.c.today; x: 3; y: (grid.ch < 52 ? (parent.height - height) / 2 : 3)
                                    width: 28; height: Math.min(28, parent.height - 4); radius: 14; color: Theme.info }
                        Text {
                            x: cell.c.today ? 3 : 8; y: grid.ch < 52 ? (parent.height - height) / 2 : (cell.c.today ? 7 : 6)
                            width: cell.c.today ? 28 : implicitWidth; horizontalAlignment: Text.AlignHCenter
                            text: cell.c.day
                            color: cell.c.today ? "white" : cell.c.state === "past" || cell.c.state === "blocked" || !cell.c.inMonth ? Theme.text3 : Theme.text
                            font.pixelSize: cell.c.today ? 17 : 14; font.weight: cell.c.today ? Font.Bold : Font.Normal; font.family: Theme.font
                            font.strikeout: cell.c.state === "blocked"
                        }
                        // picked: a round badge with the order of this publication (1, 2, 3… by date)
                        NumBadge { visible: cell.c.picked && cell.c.n > 0; n: cell.c.n; d: grid.ch < 52 ? 18 : 22
                                   anchors.right: parent.right; anchors.top: parent.top
                                   anchors.margins: grid.ch < 52 ? (parent.height - d) / 2 : 5 }
                        Icon { visible: cell.c.picked && cell.c.n === 0; anchors.right: parent.right; anchors.top: parent.top
                               anchors.margins: grid.ch < 52 ? (parent.height - 14) / 2 : 6
                               name: "check"; size: 14; stroke: 2.6; color: "white" }
                        // low window: only dots — my publications (white) and other chats (red if busy)
                        Row {
                            visible: grid.ch < 52
                            anchors.right: parent.right; anchors.rightMargin: cell.c.picked ? 28 : 8
                            anchors.verticalCenter: parent.verticalCenter; spacing: 3
                            Repeater { model: Math.min(3, cell.c.mine)
                                       Rectangle { width: 5; height: 5; radius: 3; color: Theme.text } }
                            Repeater { model: Math.min(3, (cell.c.draft || []).length)
                                       Rectangle { width: 5; height: 5; radius: 3; color: "transparent"; border.color: Theme.accent; border.width: 1.5 } }
                            Repeater { model: cell.c.state === "past" ? 0 : Math.min(3, cell.c.others)
                                       Rectangle { width: 5; height: 5; radius: 3
                                                   color: cell.c.state === "busy" ? Theme.errorText : Theme.text3 } }
                        }
                        Column {
                            visible: grid.ch >= 52
                            x: 8; anchors.bottom: parent.bottom; anchors.bottomMargin: 6; width: parent.width - 14
                            spacing: 1
                            Repeater {
                                model: cell.mineItems.slice(0, cell.slots)
                                Text { width: parent.width; elide: Text.ElideRight; text: modelData.time + " " + modelData.channel
                                       color: modelData.status === "sent" ? Theme.sent : modelData.status === "error" ? Theme.errorText : Theme.text
                                       opacity: modelData.ghost ? 0.4 : 1; font.strikeout: modelData.ghost === true
                                       font.pixelSize: 10; font.family: Theme.font }
                            }
                            // the proposed auto-spread: dashed «+ time chat» lines in the accent colour
                            Repeater {
                                model: (cell.c.draft || []).slice(0, Math.max(0, cell.slots - Math.min(cell.mineItems.length, cell.slots)))
                                Text { width: parent.width; elide: Text.ElideRight; text: "+ " + modelData.time + " " + modelData.channel
                                       color: Theme.accent; font.italic: true; font.pixelSize: 10; font.family: Theme.font }
                            }
                            Text { visible: cell.c.others > 0 && cell.c.state !== "past"; width: parent.width; elide: Text.ElideRight
                                   text: Theme.tr("plan_others", [cell.c.others])
                                   color: cell.c.state === "busy" ? Theme.errorText : Theme.text2; font.pixelSize: 10; font.family: Theme.font }
                            Text { visible: cell.c.state === "advised" && !cell.c.picked; text: backend.s.plan_legend_advised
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
                        { t: backend.s.plan_legend_advised, c: root.advisedC }, { t: backend.s.plan_legend_free, c: root.freeC },
                        { t: backend.s.plan_legend_busy, c: root.busyC }, { t: backend.s.plan_legend_blocked, c: Theme.text3, k: "off" },
                        { t: backend.s.plan_legend_count, c: Theme.text2, k: "count" }])
                Row {
                    spacing: 6
                    Rectangle { visible: modelData.k === "count"; width: 14; height: 14; radius: 7; anchors.verticalCenter: parent.verticalCenter
                                color: "transparent"; border.color: Theme.text2; border.width: 1.5
                                Text { anchors.centerIn: parent; text: "2"; color: Theme.text2; font.pixelSize: 9; font.family: Theme.font } }
                    Rectangle { visible: modelData.k !== "count"; width: 14; height: 14; radius: 2; anchors.verticalCenter: parent.verticalCenter
                                color: modelData.k === "picked" ? root.tint(modelData.c, 0.55) : modelData.k === "window" ? root.tint(modelData.c, 0.24)
                                     : modelData.k === "off" ? "transparent" : root.tint(modelData.c, 0.2)
                                border.color: modelData.k === "picked" ? Theme.text : modelData.c; border.width: modelData.k === "picked" ? 2 : 1.5 }
                    Text { text: modelData.t; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                           anchors.verticalCenter: parent.verticalCenter }
                }
            }
            InfoTip { size: 14; text: backend.s.plan_busy_i }
        }
        Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: backend.s.pick_hint; color: Theme.text3
               font.pixelSize: Theme.fsSmall; font.family: Theme.font }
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
