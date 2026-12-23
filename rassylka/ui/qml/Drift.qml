import QtQuick

// Now and then a tiny letter drifts across the window, so faint that it is seen only by someone looking for it.
// A slow clock moves them: between two flights nothing is drawn at all.
Item {
    id: root
    property bool on: true
    property real now: 0
    readonly property bool alive: on && visible && Theme.animLevel === "full"
    Timer { interval: 50; repeat: true; running: root.alive; onTriggered: { root.now += 0.05; root.step() } }
    signal step()
    Repeater {
        model: 3
        Item {
            id: s
            property real start: 2 + index * 9
            property real len: 20
            property real ax: 0
            property real ay: 0
            property real bx: 0
            property real by: 0
            readonly property real k: Math.max(0, Math.min(1, (root.now - start) / len))
            function next() {
                len = 16 + Math.random() * 12
                var right = Math.random() < 0.7
                ax = right ? -20 : root.width + 20
                bx = right ? root.width * (0.6 + Math.random() * 0.5) : root.width * (0.4 - Math.random() * 0.5)
                ay = root.height * (0.25 + Math.random() * 0.75)
                by = ay - root.height * (0.15 + Math.random() * 0.3)
            }
            Component.onCompleted: next()
            // a new flight is set up between two steps of the clock, not while the position is being worked out
            Connections { target: root; function onStep() { if (s.k >= 1) { s.start = root.now + 5 + Math.random() * 18; s.next() } } }
            visible: root.alive && k > 0 && k < 1
            x: ax + (bx - ax) * k; y: ay + (by - ay) * k + Math.sin(k * 9 + index) * 8
            opacity: Math.sin(Math.PI * k) * (Theme.light ? 0.2 : 0.17)
            rotation: -12 + Math.sin(k * 7) * 8
            Envelope { width: 11 - index; height: width * 0.7; stroke: 1; fill: "transparent"; line: Theme.text }
        }
    }
}
