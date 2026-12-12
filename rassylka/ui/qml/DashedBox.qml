import QtQuick
import QtQuick.Shapes

Item {
    id: root
    property color color: "#7A7D83"
    property real r: 10
    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: root.color; strokeWidth: 1; fillColor: "transparent"
            strokeStyle: ShapePath.DashLine; dashPattern: [3, 3]
            startX: root.r; startY: 0
            PathLine { x: root.width - root.r; y: 0 }
            PathArc { x: root.width; y: root.r; radiusX: root.r; radiusY: root.r }
            PathLine { x: root.width; y: root.height - root.r }
            PathArc { x: root.width - root.r; y: root.height; radiusX: root.r; radiusY: root.r }
            PathLine { x: root.r; y: root.height }
            PathArc { x: 0; y: root.height - root.r; radiusX: root.r; radiusY: root.r }
            PathLine { x: 0; y: root.r }
            PathArc { x: root.r; y: 0; radiusX: root.r; radiusY: root.r }
        }
    }
}
