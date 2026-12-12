import QtQuick

// Start-up: the logo assembles from pieces + short glitch, ≤ 1.2 s (п.14.2).
Rectangle {
    id: root
    color: Theme.bg
    signal finished()
    property real asm: 0
    property real gl: 0

    Item {
        anchors.centerIn: parent
        width: 180; height: 180
        Logo { s: 180; assembled: root.asm; x: root.gl * 6; opacity: 0.8; visible: root.gl !== 0
               layer.enabled: true; layer.samplerName: "src" }
        Logo { id: main; s: 180; assembled: root.asm }
        Rectangle { visible: root.gl !== 0; width: 180; height: 8; y: 70 + root.gl * 30; color: Theme.infoLight; opacity: 0.5 }
        Rectangle { visible: root.gl !== 0; width: 140; height: 5; x: 30; y: 120 - root.gl * 40; color: Theme.accent; opacity: 0.6 }
    }
    Text { anchors.horizontalCenter: parent.horizontalCenter; anchors.top: parent.verticalCenter; anchors.topMargin: 120
           text: backend.s.app_name; color: Theme.text; opacity: root.asm; font.pixelSize: 18; font.family: Theme.font; font.letterSpacing: 1 }

    function start() {
        if (Theme.fx) full.start()
        else if (Theme.anim) simple.start()
        else { asm = 1; root.finished() }
    }
    SequentialAnimation {
        id: full
        NumberAnimation { target: root; property: "asm"; from: 0; to: 1; duration: 650; easing.type: Easing.OutBack }
        NumberAnimation { target: root; property: "gl"; to: 1; duration: 40 }
        NumberAnimation { target: root; property: "gl"; to: -0.8; duration: 50 }
        NumberAnimation { target: root; property: "gl"; to: 0.5; duration: 40 }
        NumberAnimation { target: root; property: "gl"; to: 0; duration: 40 }
        PauseAnimation { duration: 120 }
        NumberAnimation { target: root; property: "opacity"; to: 0; duration: 220 }
        ScriptAction { script: root.finished() }
    }
    SequentialAnimation {
        id: simple
        NumberAnimation { target: root; property: "asm"; from: 0.6; to: 1; duration: 350 }
        PauseAnimation { duration: 150 }
        NumberAnimation { target: root; property: "opacity"; to: 0; duration: 200 }
        ScriptAction { script: root.finished() }
    }
}
