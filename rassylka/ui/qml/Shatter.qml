import QtQuick

// Login → main (п.14.2): the QR card breaks into fragments, the main screen is assembled from them. ~700 ms.
Item {
    id: root
    property url cardImg
    property url mainImg
    property rect cardRect
    property int cols: 8
    property int rows: 6
    property real p: 0      // card explode 0→1
    property real q: 0      // main assemble 0→1
    signal finished()
    visible: false

    function run(cardItem, mainItem) {
        cardRect = cardItem.mapToItem(root, 0, 0, cardItem.width, cardItem.height)
        cardItem.grabToImage(function (r1) {
            cardImg = r1.url
            mainItem.grabToImage(function (r2) {
                mainImg = r2.url
                p = 0; q = 0
                visible = true
                seq.restart()
            })
        })
    }
    SequentialAnimation {
        id: seq
        ParallelAnimation {
            NumberAnimation { target: root; property: "p"; from: 0; to: 1; duration: 420; easing.type: Easing.InQuad }
            SequentialAnimation {
                PauseAnimation { duration: 180 }
                NumberAnimation { target: root; property: "q"; from: 0; to: 1; duration: 520; easing.type: Easing.OutCubic }
            }
        }
        ScriptAction { script: { root.visible = false; root.finished() } }
    }
    Rectangle { anchors.fill: parent; color: Theme.bg }
    // main screen fragments flying in
    Repeater {
        model: root.visible ? root.cols * root.rows : 0
        delegate: Item {
            readonly property int cx: index % root.cols
            readonly property int cy: Math.floor(index / root.cols)
            readonly property real tw: root.width / root.cols
            readonly property real th: root.height / root.rows
            readonly property real rx: (Math.random() - 0.5) * root.width * 0.6
            readonly property real ry: (Math.random() - 0.5) * root.height * 0.6
            readonly property real rr: (Math.random() - 0.5) * 60
            readonly property real k: Math.max(0, Math.min(1, root.q * 1.3 - Math.random() * 0.0 - (cx + cy) * 0.02))
            x: cx * tw + rx * (1 - k); y: cy * th + ry * (1 - k)
            width: tw; height: th
            rotation: rr * (1 - k)
            opacity: k
            clip: true
            Image { source: root.mainImg; x: -parent.cx * parent.tw; y: -parent.cy * parent.th; width: root.width; height: root.height }
        }
    }
    // QR card fragments flying apart
    Repeater {
        model: root.visible ? 6 * 5 : 0
        delegate: Item {
            readonly property int cx: index % 6
            readonly property int cy: Math.floor(index / 6)
            readonly property real tw: root.cardRect.width / 6
            readonly property real th: root.cardRect.height / 5
            readonly property real ang: Math.atan2(cy - 2, cx - 2.5) + (Math.random() - 0.5) * 0.8
            readonly property real dist: 300 + Math.random() * 500
            readonly property real rr: (Math.random() - 0.5) * 240
            x: root.cardRect.x + cx * tw + Math.cos(ang) * dist * root.p
            y: root.cardRect.y + cy * th + Math.sin(ang) * dist * root.p
            width: tw; height: th
            rotation: rr * root.p
            scale: 1 - root.p * 0.4
            opacity: 1 - root.p
            clip: true
            Image { source: root.cardImg; x: -parent.cx * parent.tw; y: -parent.cy * parent.th
                    width: root.cardRect.width; height: root.cardRect.height }
            // chromatic edge for the glitchy look
            Rectangle { anchors.fill: parent; color: "transparent"; border.color: index % 3 === 0 ? "#80A6C3E8" : Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.5); border.width: 1; opacity: root.p > 0.05 ? 1 : 0 }
        }
    }
}
