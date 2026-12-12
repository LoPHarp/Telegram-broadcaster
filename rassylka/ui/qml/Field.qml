import QtQuick
import QtQuick.Controls

TextField {
    id: f
    property string icon: ""
    property bool center: false
    property bool monoFont: false
    color: Theme.text
    placeholderTextColor: Theme.text2
    font.pixelSize: monoFont ? Theme.fsSmall : Theme.fs
    font.family: monoFont ? Theme.mono : Theme.font
    leftPadding: icon !== "" ? 26 : 8
    rightPadding: 8
    topPadding: 0; bottomPadding: 0
    verticalAlignment: TextInput.AlignVCenter
    horizontalAlignment: center ? TextInput.AlignHCenter : TextInput.AlignLeft
    implicitHeight: Theme.ctlH
    selectByMouse: true
    selectionColor: Theme.accent
    background: Rectangle {
        radius: Theme.radius
        color: Theme.bg
        border.color: f.activeFocus ? Theme.accent : Theme.border
        Icon { visible: f.icon !== ""; name: f.icon; size: 12; stroke: 2; x: 8; anchors.verticalCenter: parent.verticalCenter; color: Theme.text2 }
    }
}
