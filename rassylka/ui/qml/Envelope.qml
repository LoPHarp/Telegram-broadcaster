import QtQuick
import QtQuick.Shapes

// A small closed letter: a planned post on its way to the calendar, a sent one on its way to Telegram.
Item {
    id: root
    property color fill: "#FFFFFF"
    property color line: Theme.accent
    property real stroke: 1.6
    implicitWidth: 34; implicitHeight: 24
    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: root.line; strokeWidth: root.stroke; fillColor: root.fill; joinStyle: ShapePath.RoundJoin
            startX: 1; startY: 1
            PathLine { x: root.width - 1; y: 1 }
            PathLine { x: root.width - 1; y: root.height - 1 }
            PathLine { x: 1; y: root.height - 1 }
            PathLine { x: 1; y: 1 }
        }
        ShapePath {
            strokeColor: root.line; strokeWidth: root.stroke; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; capStyle: ShapePath.RoundCap
            startX: 1; startY: 1.5
            PathLine { x: root.width / 2; y: root.height * 0.6 }
            PathLine { x: root.width - 1; y: 1.5 }
        }
    }
}
