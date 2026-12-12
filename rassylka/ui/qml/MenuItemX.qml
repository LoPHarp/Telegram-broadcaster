import QtQuick
import QtQuick.Controls

MenuItem {
    id: it
    property string shortcutText: ""
    property bool danger: false
    implicitHeight: Theme.ctlH
    implicitWidth: 240
    leftPadding: 22; rightPadding: 10
    contentItem: Item {
        Text { anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter
               text: it.text; color: !it.enabled ? Theme.text3 : it.danger ? Theme.errorText : (it.highlighted ? Theme.selText : Theme.text)
               font.pixelSize: Theme.fs; font.family: Theme.font }
        Text { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; visible: it.shortcutText !== ""
               text: it.shortcutText; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
    }
    indicator: Icon { visible: it.checkable && it.checked; name: "check"; size: 12; stroke: 2.2; color: Theme.text
                      x: 6; anchors.verticalCenter: parent.verticalCenter }
    arrow: Icon { visible: it.subMenu !== null; name: "right"; size: 10; x: it.width - 16; anchors.verticalCenter: parent.verticalCenter }
    background: Rectangle { color: it.highlighted ? Theme.accentSoft : "transparent"; radius: Theme.radiusSmall }
}
