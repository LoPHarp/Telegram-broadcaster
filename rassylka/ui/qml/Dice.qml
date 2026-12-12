import QtQuick

// A die button: on click it spins, its face flickers through numbers and stops on a new one,
// then `rolled` fires (the caller changes the range, the day or the time).
Item {
    id: root
    property bool canRoll: true
    property string tip: ""
    signal rolled()
    width: 26; height: 26
    property bool rolling: false
    property int face: 1 + Math.floor(Math.random() * 6)

    Rectangle {
        anchors.fill: parent; radius: Theme.radius
        color: ma.containsMouse && root.canRoll ? Theme.hover : Theme.bg
        border.color: Theme.border
        opacity: root.canRoll ? 1 : 0.4
        DieFace { id: die; s: 15; face: root.face; anchors.centerIn: parent }
    }
    MouseArea {
        id: ma; anchors.fill: parent; hoverEnabled: true
        cursorShape: root.canRoll ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: if (root.canRoll && !root.rolling) root.roll()
    }
    Tip { text: root.tip; shown: ma.containsMouse && !root.rolling }

    function roll() {
        if (!Theme.anim) { face = newFace(); rolled(); return }
        rolling = true
        spin.restart()
        faceTimer.start()
    }
    function newFace() { var f; do { f = 1 + Math.floor(Math.random() * 6) } while (f === face); return f }
    Timer { id: faceTimer; interval: 70; repeat: true; onTriggered: root.face = 1 + Math.floor(Math.random() * 6) }
    SequentialAnimation {
        id: spin
        ParallelAnimation {
            RotationAnimation { target: die; from: 0; to: 720; duration: 650; easing.type: Easing.OutCubic }
            SequentialAnimation {
                NumberAnimation { target: die; property: "scale"; to: 1.25; duration: 160; easing.type: Easing.OutQuad }
                NumberAnimation { target: die; property: "scale"; to: 1; duration: 490; easing.type: Easing.OutBack }
            }
        }
        ScriptAction { script: { faceTimer.stop(); root.face = root.newFace(); die.rotation = 0; root.rolling = false; root.rolled() } }
    }
}
