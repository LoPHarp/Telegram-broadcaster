import QtQuick

Rectangle {
    id: d
    property int face: 5
    property real s: 14
    width: s; height: s; radius: 2
    color: "#E6E8EC"
    border.color: Theme.text2
    readonly property var pips: ({
        1: [[1, 1]], 2: [[0, 0], [2, 2]], 3: [[0, 0], [1, 1], [2, 2]], 4: [[0, 0], [2, 0], [0, 2], [2, 2]],
        5: [[0, 0], [2, 0], [1, 1], [0, 2], [2, 2]], 6: [[0, 0], [2, 0], [0, 1], [2, 1], [0, 2], [2, 2]] })
    Repeater {
        model: d.pips[d.face] || []
        delegate: Rectangle {
            width: Math.max(2, d.s * 0.18); height: width; radius: width / 2; color: "#1E1F22"
            x: d.s * (0.2 + modelData[0] * 0.3) - width / 2
            y: d.s * (0.2 + modelData[1] * 0.3) - height / 2
        }
    }
}
