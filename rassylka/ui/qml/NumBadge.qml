import QtQuick

// Round badge with the number of a picked day: in what order the publications go out.
Rectangle {
    id: b
    property int n: 0
    property real d: 20
    width: d; height: d; radius: d / 2
    color: Theme.accent
    border.color: Qt.lighter(Theme.accent, 1.6)
    Text { anchors.centerIn: parent; text: b.n; color: "white"; font.pixelSize: b.d * 0.55; font.bold: true; font.family: Theme.font }
}
