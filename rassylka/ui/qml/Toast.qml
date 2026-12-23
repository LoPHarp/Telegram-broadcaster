import QtQuick

Rectangle {
    id: t
    property string kind: "info"
    function show(msg, k) { label.text = msg; kind = k || "info"; anim.restart() }
    width: Math.min(label.implicitWidth + 32, 620); height: Math.max(32, label.implicitHeight + 16); radius: Theme.radius
    color: Theme.panel; border.color: kind === "error" ? Theme.error : Theme.borderStrong
    opacity: 0; visible: opacity > 0
    transform: Translate { id: lift }
    Text { id: label; anchors.centerIn: parent; width: parent.width - 24; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; maximumLineCount: 4; elide: Text.ElideRight
           color: t.kind === "error" ? Theme.errorText : Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
    SequentialAnimation {
        id: anim
        ParallelAnimation {
            NumberAnimation { target: t; property: "opacity"; to: 1; duration: Theme.d(170) }
            NumberAnimation { target: lift; property: "y"; from: Theme.anim ? 10 : 0; to: 0; duration: Theme.d(220); easing.type: Easing.OutCubic }
        }
        PauseAnimation { duration: 3200 + Math.max(0, label.text.length - 60) * 45 }   // a long message needs time to be read
        NumberAnimation { target: t; property: "opacity"; to: 0; duration: Theme.d(250) }
    }
}
