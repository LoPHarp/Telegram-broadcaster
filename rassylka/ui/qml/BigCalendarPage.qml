import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Calendar of all channels in the centre (opened from the «Расписание» icon).
Rectangle {
    id: root
    color: Theme.bg
    readonly property var cal: backend.bigCalendar
    function bc(b) {
        return b === "planned" ? Theme.info : b === "sent" ? Theme.sent : b === "rescheduled" ? Theme.warn
             : b === "error" ? Theme.error : b === "skipped" ? Theme.text3 : "transparent"
    }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 16
        spacing: 10
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            Text { text: backend.s.big_calendar_title; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
            Item { Layout.fillWidth: true }
            IconBtn { icon: "left"; framed: true; size: 24; onClicked: backend.bigCalendarShift(-1) }
            Text { text: root.cal.title || ""; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold; font.family: Theme.font
                   Layout.preferredWidth: 140; horizontalAlignment: Text.AlignHCenter }
            IconBtn { icon: "right"; framed: true; size: 24; onClicked: backend.bigCalendarShift(1) }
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
                    model: root.cal.cells || []
                    delegate: Rectangle {
                        width: grid.width / 7; height: grid.height / 6
                        readonly property var c: modelData
                        color: c.window ? Theme.cycleWindow : (c.inMonth ? Theme.bg : Theme.outMonth)
                        border.color: Theme.lineInner
                        Rectangle { anchors.fill: parent; anchors.margins: 1; color: "transparent"; border.width: c.border ? 1 : 0
                                    border.color: root.bc(c.border); opacity: 0.7 }
                        Rectangle { x: 4; y: 4; width: 20; height: 18; radius: Theme.radiusSmall; color: c.today ? Theme.accent : "transparent" }
                        Text { x: 4; y: 4; width: 20; height: 18; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                               text: c.day; color: c.today ? "white" : c.inMonth && !c.blocked ? Theme.text : Theme.text3
                               font.pixelSize: Theme.fsSmall; font.family: Theme.font; font.strikeout: c.blocked === true }
                        Text { visible: c.blocked === true; anchors.right: parent.right; anchors.rightMargin: 6; y: 6
                               text: backend.s.legend_blocked; color: Theme.text3; font.pixelSize: 10; font.family: Theme.font }
                        Column {
                            x: 6; y: 26; width: parent.width - 10; spacing: 2
                            clip: true; height: parent.height - 30
                            Repeater {
                                model: c.items
                                Row {
                                    spacing: 4; width: parent.width
                                    Rectangle { width: 6; height: 6; radius: 1; color: root.bc(modelData.status); anchors.verticalCenter: parent.verticalCenter }
                                    Text { id: tm; text: modelData.time; color: Theme.text2; font.pixelSize: 10; font.family: Theme.mono
                                           anchors.verticalCenter: parent.verticalCenter }
                                    Text { text: modelData.channel; color: Theme.text; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                                           elide: Text.ElideRight; width: parent.width - tm.width - 18 }
                                }
                            }
                        }
                    }
                }
            }
        }
        // легенда: что значат цвета и точки (серый фон клеток тоже расшифрован)
        Flow {
            Layout.fillWidth: true; spacing: 16
            Repeater {
                model: [
                    { t: backend.s.legend_planned, c: Theme.info, k: "dot" },
                    { t: backend.s.legend_sent, c: Theme.sent, k: "dot" },
                    { t: backend.s.legend_rescheduled, c: Theme.warn, k: "dot" },
                    { t: backend.s.legend_error, c: Theme.error, k: "dot" },
                    { t: backend.s.legend_skipped, c: Theme.text3, k: "dot" },
                    { t: backend.s.legend_window, c: Theme.cycleWindow, k: "box" },
                    { t: backend.s.legend_blocked, c: Theme.text3, k: "off" },
                    { t: backend.s.legend_today_cell, c: Theme.accent, k: "today" },
                    { t: backend.s.legend_outmonth, c: Theme.outMonth, k: "box" }]
                Row {
                    spacing: 6
                    Item {
                        width: 14; height: 14; anchors.verticalCenter: parent.verticalCenter
                        Rectangle { visible: modelData.k === "dot"; anchors.centerIn: parent; width: 8; height: 8; radius: 2; color: modelData.c }
                        Rectangle { visible: modelData.k === "box"; anchors.fill: parent; radius: 2; color: modelData.c; border.color: Theme.border }
                        Rectangle { visible: modelData.k === "today"; anchors.fill: parent; radius: Theme.radiusSmall; color: modelData.c }
                        Text { visible: modelData.k === "off"; anchors.centerIn: parent; text: "1"; color: modelData.c; font.strikeout: true
                               font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                    }
                    Text { text: modelData.t; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                           anchors.verticalCenter: parent.verticalCenter }
                }
            }
        }
    }
}
