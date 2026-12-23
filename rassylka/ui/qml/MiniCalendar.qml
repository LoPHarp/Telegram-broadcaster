import QtQuick
import QtQuick.Controls

// Compact month: status borders, today framed, cycle window, tooltip on hover (п.6.5).
Item {
    id: root
    property var cal: ({})
    signal shiftRequested(int delta)
    readonly property real cw: width / 7
    implicitHeight: 22 + 6 * 24
    property real slide: 0

    function shift(delta) {
        if (!Theme.anim) { root.shiftRequested(delta); return }
        swipe.delta = delta
        swipe.restart()
    }
    SequentialAnimation {
        id: swipe
        property int delta: 1
        NumberAnimation { target: grid; property: "opacity"; to: 0; duration: 90 }
        ScriptAction { script: root.shiftRequested(swipe.delta) }
        NumberAnimation { target: grid; property: "opacity"; to: 1; duration: 140 }
    }
    function borderColor(b) {
        return b === "planned" ? Theme.info : b === "sent" ? Theme.sent : b === "rescheduled" ? Theme.warn
             : b === "error" ? Theme.error : b === "skipped" ? Theme.text3 : "transparent"
    }

    Row {
        id: head
        Repeater {
            model: 7
            Text { width: root.cw; height: 22; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                   text: backend.s.wd_short.split(",")[index]; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
        }
    }
    Grid {
        id: grid
        anchors.top: head.bottom
        columns: 7
        Repeater {
            model: root.cal.cells || []
            delegate: Item {
                id: cell
                width: root.cw; height: 24
                readonly property var c: modelData
                Rectangle {
                    anchors.fill: parent; anchors.margins: 1
                    radius: Theme.radiusSmall
                    color: cellMa.containsMouse ? Theme.hover : cell.c.window ? Theme.cycleWindow : "transparent"
                    border.width: cell.c.border ? 1 : 0
                    border.color: root.borderColor(cell.c.border)
                    Rectangle { visible: cell.c.today; anchors.centerIn: parent; width: 22; height: 17; radius: 3
                                color: "transparent"; border.color: Theme.text; border.width: 1.5 }
                    Text {
                        anchors.centerIn: parent
                        text: cell.c.day
                        color: !cell.c.inMonth ? Theme.text3
                               : cell.c.border === "planned" ? Theme.infoLight : cell.c.border === "error" ? Theme.errorBadgeText
                               : cell.c.border === "rescheduled" ? Theme.warn : cell.c.blocked ? Theme.text3 : Theme.text
                        font.pixelSize: Theme.fsSmall; font.family: Theme.font; font.strikeout: cell.c.blocked === true; font.bold: cell.c.today === true
                    }
                }
                MouseArea { id: cellMa; anchors.fill: parent; hoverEnabled: true }
                ToolTip {
                    visible: cellMa.containsMouse && (cell.c.items.length > 0 || cell.c.window)
                    delay: 200
                    padding: 8
                    scale: Theme.zoom; transformOrigin: Popup.TopLeft
                    contentItem: Column {
                        spacing: 4
                        Text { visible: cell.c.items.length === 0; text: backend.s.cal_window; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
                        Repeater {
                            model: cell.c.items
                            delegate: Row {
                                spacing: 6
                                Rectangle { width: 7; height: 7; radius: 1; anchors.verticalCenter: parent.verticalCenter
                                            color: root.borderColor(modelData.status) }
                                Text { text: modelData.time; color: Theme.text; font.pixelSize: Theme.fsSmall; font.family: Theme.mono
                                       anchors.verticalCenter: parent.verticalCenter }
                                Avatar { size: 14; source: modelData.avatar || ""; initials: (modelData.initials || "?").charAt(0); color: modelData.color || "#4A5568"
                                         anchors.verticalCenter: parent.verticalCenter }
                                Text { text: modelData.channel; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
                                Text { text: modelData.statusText; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                                       anchors.verticalCenter: parent.verticalCenter }
                            }
                        }
                    }
                    background: Rectangle { color: Theme.panel; radius: Theme.radius; border.color: Theme.borderStrong }
                }
            }
        }
    }
}
