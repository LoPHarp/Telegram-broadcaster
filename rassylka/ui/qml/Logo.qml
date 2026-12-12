import QtQuick
import QtQuick.Shapes

// Paper plane in red and silver; `assembled` 0→1 flies the pieces into place.
Item {
    id: root
    property real s: 160
    property real assembled: 1
    width: s; height: s
    readonly property var pieces: [
        { pts: [[.18, .50], [.82, .22], [.46, .60]], col: "accent", dx: -1.2, dy: -0.6, rot: -70 },
        { pts: [[.46, .60], [.82, .22], [.62, .80]], col: "#C9CCD2", dx: 1.1, dy: 0.9, rot: 80 },
        { pts: [[.46, .60], [.62, .80], [.48, .78]], col: "#8A8E96", dx: -0.4, dy: 1.3, rot: 120 }
    ]
    Repeater {
        model: root.pieces
        delegate: Shape {
            width: root.s; height: root.s
            readonly property real k: 1 - root.assembled
            x: modelData.dx * root.s * k
            y: modelData.dy * root.s * k
            rotation: modelData.rot * k
            opacity: Math.min(1, root.assembled * 1.6)
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                fillColor: modelData.col === "accent" ? Theme.accent : modelData.col; strokeColor: "transparent"
                startX: modelData.pts[0][0] * root.s; startY: modelData.pts[0][1] * root.s
                PathLine { x: modelData.pts[1][0] * root.s; y: modelData.pts[1][1] * root.s }
                PathLine { x: modelData.pts[2][0] * root.s; y: modelData.pts[2][1] * root.s }
                PathLine { x: modelData.pts[0][0] * root.s; y: modelData.pts[0][1] * root.s }
            }
        }
    }
}
