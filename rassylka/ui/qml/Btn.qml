import QtQuick

// Flat button: secondary (panel + strong border), primary (accent), ghost (toolbar), danger.
Item {
    id: root
    property string text: ""
    property string icon: ""
    property string kind: "secondary"
    property real fontSize: Theme.fs
    property bool compact: false        // toolbar: icon only, text in the tooltip
    property string tip: ""
    signal clicked()
    implicitHeight: Theme.ctlH
    implicitWidth: row.implicitWidth + (compact && icon !== "" ? 16 : 22)
    opacity: enabled ? 1 : 0.45
    scale: ma.pressed ? 0.96 : 1
    Behavior on scale { NumberAnimation { duration: Theme.d(90); easing.type: Easing.OutCubic } }

    Rectangle {
        anchors.fill: parent
        radius: Theme.radius
        color: root.kind === "primary" ? (ma.pressed ? Qt.darker(Theme.accent, 1.15) : ma.containsMouse ? Qt.lighter(Theme.accent, 1.12) : Theme.accent)
             : root.kind === "ghost" ? (ma.pressed ? Theme.borderStrong : ma.containsMouse ? Theme.hover : "transparent")
             : (ma.pressed ? Theme.borderStrong : ma.containsMouse ? Theme.hover : Theme.panel)
        border.width: root.kind === "ghost" || root.kind === "primary" ? 0 : 1
        border.color: root.kind === "danger" ? Theme.error : ma.containsMouse && root.enabled ? Theme.accent : Theme.borderStrong
        Behavior on border.color { ColorAnimation { duration: Theme.d(120) } }
        Behavior on color { ColorAnimation { duration: Theme.d(120) } }
    }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 6
        Icon { visible: root.icon !== ""; name: root.icon; size: 15; anchors.verticalCenter: parent.verticalCenter
               color: root.kind === "primary" ? "white" : Theme.textMenu }
        Text {
            visible: !root.compact || root.icon === ""
            text: root.text
            color: root.kind === "primary" ? "white" : root.kind === "danger" ? Theme.errorText : Theme.textMenu
            font.pixelSize: root.fontSize; font.family: Theme.font
            anchors.verticalCenter: parent.verticalCenter
        }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
    Tip { text: root.compact ? root.text : root.tip; shown: ma.containsMouse && (root.compact || root.tip !== "") }
}
