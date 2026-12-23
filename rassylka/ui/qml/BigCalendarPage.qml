import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Calendar of all channels in the centre (opened from the «Расписание» icon).
Rectangle {
    id: root
    color: Theme.bg; radius: 9
    readonly property var cal: backend.bigCalendar
    function bc(b) {
        return b === "planned" ? Theme.info : b === "sent" ? Theme.ok : b === "rescheduled" ? Theme.warn
             : b === "error" ? Theme.error : b === "skipped" ? Theme.text2 : "transparent"
    }
    // a legend entry or a day was clicked: what it means, where to change it, and its cells blink
    property string about: ""          // legend key
    property int day: -1               // index of the clicked cell
    property int flashRun: 0
    readonly property var aboutKeys: ({ planned: "cal_about_planned", sent: "cal_about_sent", rescheduled: "cal_about_rescheduled", error: "cal_about_error", skipped: "cal_about_skipped", window: "cal_about_window", blocked: "cal_about_blocked", today: "cal_about_today", outmonth: "cal_about_outmonth" })
    readonly property var statusKeys: ["planned", "sent", "rescheduled", "error", "skipped"]
    function matches(c, key) {
        if (!c.inMonth) return false
        if (key === "window") return c.window === true
        if (key === "blocked") return c.blocked === true
        if (key === "today") return c.today === true
        return (c.items || []).some(function (it) { return it.status === key })
    }
    function count(key) { return (cal.cells || []).filter(function (c) { return matches(c, key) }).length }
    function explain(key) {
        day = -1
        about = key
        flashRun += 1
    }
    onVisibleChanged: if (!visible) { about = ""; day = -1; glowOff.stop(); glowDays = []; glowRuns = [] }
    // the days and posts that were just planned: they glow for five seconds (after their letter has landed, if it flies)
    property var glowDays: []
    property var glowRuns: []
    property var here: []              // days whose letter has landed
    signal hit(string iso)
    function show(days, runs) {
        about = ""; day = -1
        here = Theme.anim ? [] : days
        glowRuns = runs; glowDays = days
        glowOff.interval = Theme.anim ? 6400 : 5000
        glowOff.restart()
    }
    function arrived(iso) { here = here.concat([iso]); hit(iso) }
    function cellOf(iso) {
        var cs = cal.cells || []
        for (var i = 0; i < cs.length; ++i)
            if (cs[i].date === iso && cs[i].inMonth) { var c = cellRep.itemAt(i); return c ? { item: c, x: 0, y: 0, w: c.width, h: c.height } : null }
        return null
    }
    Timer { id: glowOff; onTriggered: { root.glowDays = []; root.glowRuns = [] } }
    Connections { target: backend; function onBigCalendarChanged() { if (!root.cal.cells) return; if (root.day >= root.cal.cells.length) root.day = -1 } }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 16
        spacing: 10
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            Text { text: backend.s.big_calendar_title; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
            Item { Layout.fillWidth: true }
            IconBtn { icon: "left"; framed: true; size: 24; onClicked: { root.day = -1; backend.bigCalendarShift(-1) } }
            Text { text: root.cal.title || ""; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold; font.family: Theme.font
                   Layout.preferredWidth: 140; horizontalAlignment: Text.AlignHCenter }
            IconBtn { icon: "right"; framed: true; size: 24; onClicked: { root.day = -1; backend.bigCalendarShift(1) } }
        }
        Item {
            Layout.fillWidth: true; Layout.fillHeight: true
            Row {
                id: head
                Repeater {
                    model: 7
                    Text { width: grid.width / 7; height: 22; leftPadding: 6; verticalAlignment: Text.AlignVCenter
                           text: backend.s.wd_short.split(",")[index]; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                }
            }
            Grid {
                id: grid
                anchors.top: head.bottom; width: parent.width; height: parent.height - head.height
                columns: 7
                Repeater {
                    id: cellRep
                    model: root.cal.cells || []
                    delegate: Rectangle {
                        id: cell
                        width: grid.width / 7; height: grid.height / 6
                        readonly property var c: modelData
                        readonly property bool glowing: root.glowDays.indexOf(c.date) >= 0 && root.here.indexOf(c.date) >= 0
                        // another month is plain black: no colours, no «may go out», nothing to read as a status
                        color: !c.inMonth ? Theme.outMonth : c.window ? Theme.cycleWindow : Theme.bg
                        border.color: Theme.lineInner
                        Rectangle { anchors.fill: parent; anchors.margins: 1; color: "transparent"; visible: c.inMonth
                                    border.width: c.border ? 1 : 0; border.color: root.bc(c.border); opacity: 0.7 }
                        // today: a square frame around the number, the number bold
                        Rectangle { visible: c.today; x: 4; y: 3; width: 26; height: 21; radius: 3; color: "transparent"; border.color: Theme.text; border.width: 2 }
                        Text { x: 4; y: c.today ? 3 : 4; width: c.today ? 26 : 20; height: c.today ? 21 : 18
                               horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                               text: c.day; color: c.inMonth && !c.blocked ? Theme.text : Theme.text3
                               font.pixelSize: c.today ? 13 : Theme.fsSmall; font.bold: c.today === true
                               font.family: Theme.font; font.strikeout: c.blocked === true && c.inMonth }
                        Text { visible: c.today === true; x: 34; y: 7; text: backend.s.today; color: Theme.text2; font.pixelSize: 10; font.family: Theme.font }
                        Text { visible: c.blocked === true && c.inMonth; anchors.right: parent.right; anchors.rightMargin: 6; y: 6
                               text: backend.s.legend_blocked; color: Theme.text3; font.pixelSize: 10; font.family: Theme.font }
                        Column {
                            x: 6; y: 28; width: parent.width - 10; spacing: 2
                            clip: true; height: parent.height - 32
                            opacity: c.inMonth ? 1 : 0.35
                            Repeater {
                                model: c.items
                                Row {
                                    spacing: 4; width: parent.width; height: 16
                                    readonly property bool fresh: cell.glowing && root.glowRuns.indexOf(modelData.runId) >= 0
                                    Rectangle { width: 7; height: 7; radius: 2; anchors.verticalCenter: parent.verticalCenter
                                                color: modelData.status === "skipped" ? "transparent" : root.bc(modelData.status)
                                                border.width: modelData.status === "skipped" ? 1.5 : 0; border.color: Theme.text2 }
                                    Text { id: tm; text: modelData.time; color: Theme.text2; font.pixelSize: 10; font.family: Theme.mono
                                           anchors.verticalCenter: parent.verticalCenter }
                                    Avatar { size: 14; source: modelData.avatar || ""; initials: (modelData.initials || "?").charAt(0); color: modelData.color || "#4A5568"
                                             anchors.verticalCenter: parent.verticalCenter }
                                    Text { text: modelData.channel; color: Theme.text; font.bold: parent.fresh; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                                           anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; width: parent.width - tm.width - 37 }
                                }
                            }
                        }
                        // planned a moment ago
                        Rectangle {
                            id: glow
                            property real beat: 1
                            anchors.fill: parent; anchors.margins: 1; radius: 3; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.22); border.color: Theme.info; border.width: 2
                            opacity: cell.glowing ? beat : 0
                            Behavior on opacity { enabled: !beatAnim.running; NumberAnimation { duration: Theme.d(400) } }
                            SequentialAnimation { id: beatAnim; running: cell.glowing && Theme.anim; loops: Animation.Infinite
                                NumberAnimation { target: glow; property: "beat"; from: 1; to: 0.45; duration: 620; easing.type: Easing.InOutSine }
                                NumberAnimation { target: glow; property: "beat"; to: 1; duration: 620; easing.type: Easing.InOutSine } }
                        }
                        Rectangle {
                            id: flash
                            anchors.fill: parent; color: "transparent"; border.width: 3; opacity: 0
                            border.color: root.about === "error" ? Theme.error : root.about === "rescheduled" ? Theme.warn
                                          : root.about === "sent" ? Theme.ok : Theme.info
                            Rectangle { anchors.fill: parent; color: parent.border.color; opacity: 0.25 }
                            SequentialAnimation {
                                id: blink; loops: 3
                                NumberAnimation { target: flash; property: "opacity"; to: 1; duration: 220 }
                                NumberAnimation { target: flash; property: "opacity"; to: 0.15; duration: 280 }
                                onFinished: flash.opacity = 0
                            }
                            Connections { target: root
                                          function onFlashRunChanged() { blink.stop(); flash.opacity = 0; if (root.matches(cell.c, root.about)) blink.start() } }
                        }
                        Rectangle { anchors.fill: parent; color: "transparent"; border.width: 2; border.color: Theme.text; visible: root.day === index }
                        MouseArea {
                            id: cellMa
                            anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: { root.about = ""; root.day = index }
                        }
                        Tip { shown: cellMa.containsMouse && cell.c.items.length > 0
                              text: cell.c.items.map(function (it) { return it.time + "  " + it.channel + " — " + it.statusText }).join("\n") }
                    }
                }
            }
        }
        // легенда: каждая запись — кнопка с пояснением
        Flow {
            Layout.fillWidth: true; spacing: 6
            Repeater {
                model: [
                    { key: "planned", t: backend.s.legend_planned, c: Theme.info, k: "dot" },
                    { key: "sent", t: backend.s.legend_sent, c: Theme.ok, k: "dot" },
                    { key: "rescheduled", t: backend.s.legend_rescheduled, c: Theme.warn, k: "dot" },
                    { key: "error", t: backend.s.legend_error, c: Theme.error, k: "dot" },
                    { key: "skipped", t: backend.s.legend_skipped, c: Theme.text2, k: "ring" },
                    { key: "window", t: backend.s.legend_window, c: Theme.cycleWindow, k: "box" },
                    { key: "blocked", t: backend.s.legend_blocked, c: Theme.text3, k: "off" },
                    { key: "today", t: backend.s.legend_today_cell, c: Theme.text, k: "today" },
                    { key: "outmonth", t: backend.s.legend_outmonth, c: Theme.outMonth, k: "box" }]
                Rectangle {
                    objectName: "legend_" + modelData.key
                    width: lr.implicitWidth + 18; height: 28; radius: 7
                    color: root.about === modelData.key ? Theme.accentSoft : (lm.containsMouse ? Theme.hover : "transparent")
                    border.color: root.about === modelData.key ? Theme.info : Theme.borderStrong
                    Row {
                        id: lr; anchors.centerIn: parent; spacing: 6
                        Item {
                            width: 14; height: 14; anchors.verticalCenter: parent.verticalCenter
                            Rectangle { visible: modelData.k === "dot" || modelData.k === "ring"; anchors.centerIn: parent; width: 9; height: 9; radius: 2
                                        color: modelData.k === "ring" ? "transparent" : modelData.c
                                        border.width: modelData.k === "ring" ? 1.5 : 0; border.color: modelData.c }
                            Rectangle { visible: modelData.k === "box"; anchors.fill: parent; radius: 2; color: modelData.c; border.color: Theme.borderStrong }
                            Rectangle { visible: modelData.k === "today"; anchors.fill: parent; radius: 2; color: "transparent"; border.color: modelData.c; border.width: 1.5 }
                            Text { visible: modelData.k === "off"; anchors.centerIn: parent; text: "1"; color: modelData.c; font.strikeout: true
                                   font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                        }
                        Text { text: modelData.t; color: Theme.text; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                               anchors.verticalCenter: parent.verticalCenter }
                    }
                    MouseArea { id: lm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: root.about === modelData.key ? root.about = "" : root.explain(modelData.key) }
                }
            }
        }
        // пояснение к нажатой записи или дню
        Rectangle {
            id: info
            objectName: "calInfo"
            readonly property var cellData: root.day >= 0 && root.cal.cells ? root.cal.cells[root.day] : null
            visible: root.about !== "" || cellData !== null
            Layout.fillWidth: true; radius: 8; color: Theme.panel; border.color: Theme.borderStrong
            implicitHeight: infoCol.implicitHeight + 20
            Appear {}
            Column {
                id: infoCol
                x: 12; y: 10; width: parent.width - 52; spacing: 6
                Text {
                    width: parent.width; wrapMode: Text.WordWrap; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font
                    text: info.cellData ? info.cellData.dayText + (info.cellData.items.length ? "" : " — " + backend.s.cal_day_empty)
                          : root.about ? Theme.tr(root.aboutKeys[root.about]) : ""
                }
                Text {
                    visible: root.statusKeys.indexOf(root.about) >= 0 || root.about === "window" || root.about === "blocked"
                    width: parent.width; wrapMode: Text.WordWrap; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                    text: visible ? (root.count(root.about) > 0 ? Theme.tr("cal_found", [root.count(root.about)]) : backend.s.cal_none) : ""
                }
                Repeater {
                    model: info.cellData ? info.cellData.items : []
                    Row { spacing: 8; width: infoCol.width
                    Avatar { id: ia; size: 18; source: modelData.avatar || ""; initials: modelData.initials || "?"; color: modelData.color || "#4A5568" }
                    Text { width: parent.width - 26; wrapMode: Text.WordWrap; color: modelData.status === "error" ? Theme.errorText : Theme.text2
                           font.pixelSize: Theme.fsSmall; font.family: Theme.font; anchors.verticalCenter: ia.verticalCenter
                           text: modelData.time + "  " + modelData.channel + " — " + modelData.statusText + (modelData.why ? ": " + modelData.why : "") } }
                }
                Flow {
                    width: parent.width; spacing: 8
                    Btn { visible: root.about === "skipped"; icon: "gear"; text: backend.s.cal_go_missed; onClicked: backend.openSettings(3) }
                    Btn { visible: root.about === "blocked" || (info.cellData !== null && info.cellData.blocked === true)
                          icon: "gear"; text: backend.s.cal_go_blocked; onClicked: backend.openSettings(2) }
                    Btn { visible: root.about === "window"; icon: "clock"; text: backend.s.cal_go_schedule; onClicked: backend.openPage("schedule") }
                    Btn { visible: root.about === "error" || (info.cellData !== null && info.cellData.items.some(function (it) { return it.status === "error" }))
                          icon: "doc"; text: backend.s.cal_go_journal; onClicked: backend.openPage("journal") }
                }
            }
            IconBtn { anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 8; icon: "close"; size: 22; iconSize: 11
                      onClicked: { root.about = ""; root.day = -1 } }
        }
    }
}
