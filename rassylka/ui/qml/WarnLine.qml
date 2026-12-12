import QtQuick
import QtQuick.Layouts

Item {
    id: w
    property string text: ""
    visible: text !== ""
    Layout.fillWidth: true
    implicitHeight: t.implicitHeight + 4
    Icon { name: "warn"; size: 13; stroke: 2; color: Theme.warn; y: 2 }
    Text { id: t; x: 19; width: w.width - 19; text: w.text; wrapMode: Text.WordWrap; color: Theme.warn
           font.pixelSize: Theme.fsSmall; font.family: Theme.font }
}
