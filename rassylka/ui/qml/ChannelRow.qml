import QtQuick
import QtQuick.Controls

// 36 px row: square avatar, title, «общий/свой · next» / error / off, square toggle.
Item {
    id: row
    property bool selected: false
    property bool collapsed: false
    signal clicked()
    signal toggled(bool on)
    signal removeRequested()
    height: collapsed ? 0 : Theme.listRowH
    visible: height > 0
    clip: true

    function glitch() { if (Theme.anim) flashAnim.restart() }

    Rectangle {
        anchors.fill: parent
        color: row.selected ? Theme.accentSoft : (ma.containsMouse ? Theme.hover : "transparent")
    }
    Rectangle { id: flash; anchors.fill: parent; color: Theme.error; opacity: 0 }

    Avatar {
        id: av; x: 12; anchors.verticalCenter: parent.verticalCenter; size: 24
        source: model.avatar; initials: model.initials; color: model.color; dim: !model.enabled
    }
    Column {
        anchors.left: av.right; anchors.leftMargin: 8
        anchors.right: tg.left; anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        Text { width: parent.width; text: model.title; elide: Text.ElideRight; font.pixelSize: Theme.fs; font.family: Theme.font
               color: row.selected ? Theme.selText : (model.enabled ? Theme.text : Theme.text2) }
        Text { width: parent.width; text: model.sub; elide: Text.ElideRight; font.pixelSize: Theme.fsSmall; font.family: Theme.font
               lineHeight: 14; lineHeightMode: Text.FixedHeight
               color: model.subKind === "error" ? Theme.errorText : row.selected ? Theme.selSub
                      : model.subKind === "next" ? Theme.info : Theme.text2 }
    }
    Toggle { id: tg; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
             checked: model.enabled; inverted: row.selected; onToggled: (v) => row.toggled(v) }
    MouseArea {
        id: ma; anchors.fill: parent; anchors.rightMargin: 40; hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: (m) => { if (m.button === Qt.RightButton) menu.popup(); else row.clicked() }
    }
    Tip { text: model.errorText; shown: model.error && ma.containsMouse }
    MenuX {
        id: menu
        implicitWidth: 200
        MenuItemX { text: backend.s.ch_remove; danger: true; onTriggered: row.removeRequested() }
    }
    SequentialAnimation {
        id: flashAnim
        NumberAnimation { target: flash; property: "opacity"; to: 0.3; duration: 80 }
        NumberAnimation { target: flash; property: "opacity"; to: 0; duration: 700 }
    }
}
