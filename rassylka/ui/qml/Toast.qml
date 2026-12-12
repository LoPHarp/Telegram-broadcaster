import QtQuick

Rectangle {
    id: t
    property string kind: "info"
    function show(msg, k) { label.text = msg; kind = k || "info"; anim.restart() }
    width: Math.min(label.implicitWidth + 32, 560); height: 32; radius: Theme.radius
    color: Theme.panel; border.color: kind === "error" ? Theme.error : Theme.borderStrong
    opacity: 0; visible: opacity > 0
    Text { id: label; anchors.centerIn: parent; width: parent.width - 24; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
           color: t.kind === "error" ? Theme.errorText : Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
    SequentialAnimation {
        id: anim
        NumberAnimation { target: t; property: "opacity"; to: 1; duration: Theme.d(150) }
        PauseAnimation { duration: 3200 }
        NumberAnimation { target: t; property: "opacity"; to: 0; duration: Theme.d(250) }
    }
}
