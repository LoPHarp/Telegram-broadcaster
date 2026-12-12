import QtQuick

// Telegram-like album grid for up to 10 media.
Item {
    id: root
    property var items: []
    property real gap: 2
    readonly property var rows: {
        var n = Math.min(items.length, 10)
        var L = { 1: [1], 2: [2], 3: [1, 2], 4: [2, 2], 5: [2, 3], 6: [3, 3], 7: [3, 4], 8: [2, 3, 3], 9: [3, 3, 3], 10: [3, 3, 4] }
        return L[n] || []
    }
    height: items.length === 0 ? 0 : (rows.length === 1 && rows[0] === 1 ? width * 0.72
            : rows.length === 1 ? width * 0.42 : width * (rows.length === 2 ? 0.8 : 0.95))
    Column {
        anchors.fill: parent
        spacing: root.gap
        Repeater {
            model: root.rows
            delegate: Row {
                id: rowItem
                property int n: modelData
                property int rowIndex: index
                property int start: { var s = 0; for (var i = 0; i < rowIndex; ++i) s += root.rows[i]; return s }
                spacing: root.gap
                height: (root.height - root.gap * (root.rows.length - 1)) * (1 / rowItem.n) / root.rows.reduce(function (a, n) { return a + 1 / n }, 0)
                Repeater {
                    model: rowItem.n
                    delegate: MediaTile {
                        width: (root.width - root.gap * (rowItem.n - 1)) / rowItem.n
                        height: rowItem.height
                        r: 0
                        att: root.items[rowItem.start + index] || ({})
                    }
                }
            }
        }
    }
}
