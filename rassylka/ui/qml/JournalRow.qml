import QtQuick

// One 25 px table row: Когда | Канал | Статус | Детали.
Item {
    id: r
    property var d: ({})
    property var cols: [0.2, 0.24, 0.18, 0.38]
    signal sendNow()
    readonly property bool canSendNow: d.status === "planned" || d.status === "rescheduled"
    height: Theme.rowH
    readonly property color stColor: d.status === "planned" ? Theme.info : d.status === "rescheduled" ? Theme.warn
                                   : d.status === "error" ? Theme.errorText : d.status === "skipped" ? Theme.text3 : Theme.text2
    readonly property color stDot: d.status === "error" ? Theme.error : stColor
    Rectangle { anchors.fill: parent; color: ma.containsMouse ? Theme.rowHover : "transparent" }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.lineInner }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
    HoverHandler { id: rowHov }
    Row {
        anchors.fill: parent
        Text { width: r.width * r.cols[0]; height: r.height; leftPadding: 12; verticalAlignment: Text.AlignVCenter
               text: r.d.date || ""; color: Theme.text; font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
        Text { width: r.width * r.cols[1]; height: r.height; leftPadding: 12; rightPadding: 8; verticalAlignment: Text.AlignVCenter
               text: r.d.channel || ""; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; elide: Text.ElideRight }
        Item {
            width: r.width * r.cols[2]; height: r.height
            Rectangle { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 1; color: r.stDot }
            Text { x: 25; width: parent.width - 30; anchors.verticalCenter: parent.verticalCenter; text: r.d.statusText || ""
                   color: r.stColor; font.pixelSize: Theme.fs; font.family: Theme.font; elide: Text.ElideRight }
        }
        Item {
            width: r.width * r.cols[3]; height: r.height
            Row {
                x: 12; anchors.verticalCenter: parent.verticalCenter; spacing: 10
                Text {
                    id: link
                    visible: (r.d.link || "") !== "" && r.d.status !== "error"
                    text: backend.s.open_in_tg; color: lm.containsMouse ? Theme.infoLight : Theme.info
                    font.pixelSize: Theme.fs; font.family: Theme.font; font.underline: true
                    MouseArea { id: lm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.openLink(r.d.link) }
                }
                Text {
                    visible: text !== ""
                    width: Math.min(implicitWidth, r.width * r.cols[3] - 24 - (link.visible ? link.width + 10 : 0))
                    text: r.d.details || ""; elide: Text.ElideRight
                    color: r.d.status === "error" ? Theme.errorText : (r.d.status === "sent" || r.d.status === "sent_late") ? Theme.warn : Theme.text2
                    font.pixelSize: Theme.fs; font.family: Theme.font
                }
            }
        }
    }
    Tip { text: r.d.details || ""; shown: ma.containsMouse && (r.d.details || "").length > 40 }
    // «Опубликовать сейчас» on a planned row (asks first)
    Rectangle {
        visible: r.canSendNow && rowHov.hovered
        z: 3
        anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
        height: 19; width: snRow.implicitWidth + 14; radius: Theme.radiusSmall
        color: snMa.containsMouse ? Theme.accent : Theme.panel; border.color: Theme.borderStrong
        Row {
            id: snRow; anchors.centerIn: parent; spacing: 4
            Icon { name: "play"; size: 10; filled: true; color: Theme.text; anchors.verticalCenter: parent.verticalCenter }
            Text { text: backend.s.send_now; color: Theme.text; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                   anchors.verticalCenter: parent.verticalCenter }
        }
        MouseArea { id: snMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: r.sendNow() }
    }
}
