import QtQuick
import QtQuick.Shapes

// The app's picture (assets/icon.svg, 512 × 512): a paper plane and a clock on a blue tile, «posts by the clock».
// `assembled` 0→1 flies the pieces into place.
Item {
    id: root
    property real s: 160
    property real assembled: 1
    readonly property real k: 1 - assembled
    readonly property real u: s / 512
    width: s; height: s

    component Tri: Shape {
        id: tri
        property var pts: []
        property color col: "white"
        property real dx: 0
        property real dy: 0
        property real rot: 0
        width: root.s; height: root.s
        x: dx * root.s * root.k; y: dy * root.s * root.k
        rotation: rot * root.k
        opacity: Math.min(1, root.assembled * 1.6)
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            fillColor: tri.col; strokeColor: tri.col; strokeWidth: 10 * root.u; joinStyle: ShapePath.RoundJoin
            startX: tri.pts[0][0] * root.u; startY: tri.pts[0][1] * root.u
            PathLine { x: tri.pts[1][0] * root.u; y: tri.pts[1][1] * root.u }
            PathLine { x: tri.pts[2][0] * root.u; y: tri.pts[2][1] * root.u }
            PathLine { x: tri.pts[0][0] * root.u; y: tri.pts[0][1] * root.u }
        }
    }
    Shape {  // the tile
        anchors.fill: parent
        opacity: Math.min(1, root.assembled)
        scale: 1 - 0.4 * root.k
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: "transparent"
            fillGradient: LinearGradient {
                x1: 16 * root.u; y1: 16 * root.u; x2: 496 * root.u; y2: 496 * root.u
                GradientStop { position: 0; color: "#8F6BFF" }
                GradientStop { position: 0.5; color: "#3A74F0" }
                GradientStop { position: 1; color: "#12C2E9" }
            }
            PathRectangle { x: 16 * root.u; y: 16 * root.u; width: 480 * root.u; height: 480 * root.u; radius: 116 * root.u }
        }
    }
    Tri { pts: [[77, 280], [399, 131], [211, 323]]; col: "#FFFFFF"; dx: -1.2; dy: -0.6; rot: -70 }
    Tri { pts: [[211, 323], [399, 131], [307, 425]]; col: "#C9DBFF"; dx: 1.1; dy: 0.9; rot: 80 }
    Tri { pts: [[211, 323], [259, 376], [224, 419]]; col: "#8FB2F7"; dx: -0.4; dy: 1.3; rot: 120 }
    Rectangle {  // the clock
        x: (372 - 86) * root.u + root.k * root.s; y: (372 - 86) * root.u + root.k * root.s
        width: 172 * root.u; height: width; radius: width / 2; color: "#1B2A6B"
        opacity: Math.min(1, root.assembled)
        Rectangle {
            anchors.centerIn: parent; width: 140 * root.u; height: width; radius: width / 2
            gradient: Gradient { GradientStop { position: 0; color: "#FFC45F" } GradientStop { position: 1; color: "#FF8149" } }
            Rectangle { x: 61 * root.u; y: 19 * root.u; width: 18 * root.u; height: 60 * root.u; radius: width / 2; color: "white" }
            Rectangle { x: 61 * root.u; y: 61 * root.u; width: 18 * root.u; height: 48 * root.u; radius: width / 2; color: "white"
                        transformOrigin: Item.Top; rotation: -59 }
        }
    }
}
