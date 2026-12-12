import QtQuick

// [ A | B | C ] with a border; the active segment is accentSoft.
Rectangle {
    id: root
    property var options: []   // [{key, label}]
    property string current: ""
    property real fontSize: Theme.fs
    property real segHeight: 26
    property bool fill: false   // segments share the width equally
    signal picked(string key)
    implicitHeight: segHeight
    implicitWidth: row.implicitWidth + 2
    radius: Theme.radius
    color: Theme.bg
    border.color: Theme.border
    clip: true
    Row {
        id: row
        x: 1; y: 1; height: parent.height - 2
        Repeater {
            model: root.options
            delegate: Rectangle {
                id: seg
                property bool sel: modelData.key === root.current
                width: root.fill ? (root.width - 2) / root.options.length : lbl.implicitWidth + 24
                height: row.height
                color: sel ? Theme.accentSoft : (ma.containsMouse ? Theme.hover : "transparent")
                Rectangle { visible: index > 0; width: 1; height: parent.height; color: Theme.border }
                Text { id: lbl; anchors.centerIn: parent; text: modelData.label; font.pixelSize: root.fontSize; font.family: Theme.font
                       font.weight: seg.sel ? Font.Medium : Font.Normal
                       color: seg.sel ? Theme.selText : (ma.containsMouse ? Theme.text : Theme.text2) }
                MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: if (!seg.sel) root.picked(modelData.key) }
            }
        }
    }
}
