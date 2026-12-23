import QtQuick
import QtQuick.Shapes

// Thin line icons, 24×24 SVG paths.
Item {
    id: root
    property string name: ""
    property color color: Theme.text2
    property real size: 16
    property real stroke: 1.8
    property bool filled: false
    implicitWidth: size
    implicitHeight: size

    readonly property var paths: ({
        "search": "M10.5 4a6.5 6.5 0 1 1 0 13a6.5 6.5 0 1 1 0-13z M15.3 15.3L20 20",
        "plus": "M12 5v14 M5 12h14",
        "close": "M6 6l12 12 M18 6L6 18",
        "down": "M6 9l6 6 6-6",
        "up": "M6 15l6-6 6 6",
        "left": "M15 6l-6 6 6 6",
        "right": "M9 6l6 6-6 6",
        "back": "M19 12H5 M11 6l-6 6 6 6",
        "journal": "M6 3h9l4 4v14H6z M15 3v4h4 M9 11h7 M9 14.5h7 M9 18h4",
        "gear": "M9.93 5.00 L10.05 2.40 L13.95 2.40 L14.07 5.00 L15.48 5.58 L17.41 3.83 L20.17 6.59 L18.42 8.52 L19.00 9.93 L21.60 10.05 L21.60 13.95 L19.00 14.07 L18.42 15.48 L20.17 17.41 L17.41 20.17 L15.48 18.42 L14.07 19.00 L13.95 21.60 L10.05 21.60 L9.93 19.00 L8.52 18.42 L6.59 20.17 L3.83 17.41 L5.58 15.48 L5.00 14.07 L2.40 13.95 L2.40 10.05 L5.00 9.93 L5.58 8.52 L3.83 6.59 L6.59 3.83 L8.52 5.58z M12 8.8a3.2 3.2 0 1 1 0 6.4a3.2 3.2 0 1 1 0-6.4z",
        "heart": "M12 20s-7.5-4.6-7.5-10A4.3 4.3 0 0 1 12 7.4A4.3 4.3 0 0 1 19.5 10c0 5.4-7.5 10-7.5 10z",
        "group": "M9 11a3.2 3.2 0 1 1 0-6.4a3.2 3.2 0 1 1 0 6.4z M3 19.5c.6-3.4 3-5.3 6-5.3s5.4 1.9 6 5.3 M16 5a3 3 0 0 1 0 6 M17.5 14.4c2 .6 3.2 2.3 3.5 5",
        "channel": "M4 10v4h3l7 4V6l-7 4z M17.5 9.5a3.5 3.5 0 0 1 0 5 M7 14l1 5h2.5l-1-5",
        "check": "M5 12.5l4.5 4.5L19 7.5",
        "clock": "M12 3.5a8.5 8.5 0 1 1 0 17a8.5 8.5 0 1 1 0-17z M12 7.5V12l3 2",
        "link": "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1.2 1.2 M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1.2-1.2",
        "file": "M7 3h7l5 5v13H7z M14 3v5h5",
        "play": "M9 7v10l8-5z",
        "trash": "M5 7h14 M10 7V5h4v2 M7 7l1 13h8l1-13",
        "logout": "M14 4h5v16h-5 M10 8l-4 4 4 4 M6 12h10",
        "attach": "M16.5 6.5l-7.8 7.8a2 2 0 0 0 2.8 2.8l7.8-7.8a4 4 0 0 0-5.7-5.7L5.8 11.4a6 6 0 0 0 8.5 8.5l6.2-6.2",
        "refresh": "M19 8a7.5 7.5 0 0 0-13.5 1.5 M5 16a7.5 7.5 0 0 0 13.5-1.5 M19 4v4h-4 M5 20v-4h4",
        "skip": "M5 12h11 M12 7l5 5-5 5 M20 6v12",
        "menu": "M4 7h16 M4 12h16 M4 17h16",
        "bookmark": "M7 4h10v16l-5-3.5L7 20z",
        "pencil": "M4 20h4L19 9l-4-4L4 16z M13.5 6.5l4 4",
        "warn": "M12 4l9 16H3z M12 10v4.5 M12 17.2v.3",
        "minus": "M5 12h14",
        "download": "M12 4v11 M7 10l5 5 5-5 M5 20h14",
        "upload": "M12 16V5 M7 10l5-5 5 5 M5 20h14",
        "lock": "M6 11h12v9H6z M8.5 11V8a3.5 3.5 0 0 1 7 0v3",
        "folder": "M4 6h6l2 2h8v11H4z",
        "list": "M8 6h13 M8 12h13 M8 18h13 M3.5 6h.01 M3.5 12h.01 M3.5 18h.01",
        "home": "M3 11.5l9-8 9 8 M5.5 10v10h13V10 M10 20v-6h4v6",
        "chart": "M4 20h16 M7 16.5v-5 M12 16.5V6.5 M17 16.5v-8",
        "calendar": "M5 4h14a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z M16 2v4 M8 2v4 M3 10h18",
        "doc": "M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z M14 3v6h6 M8 13h8 M8 17h6",
        "docPlain": "M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z M14 3v6h6",
        "user": "M12 4a4 4 0 1 1 0 8a4 4 0 1 1 0-8z M4 21a8 8 0 0 1 16 0",
        "filter": "M3 5h18l-7 8v6l-4-2v-4z",
        "dice": "M6 3h12a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3z M8.5 8.4v.2 M12 11.9v.2 M15.5 15.4v.2",
        "megaphone": "M3 11v2a1 1 0 0 0 1 1h3l5 4V6L7 10H4a1 1 0 0 0-1 1z M16 9a3 3 0 0 1 0 6",
        "chevronRight": "M9 6l6 6-6 6",
        "help": "M12 3.5a8.5 8.5 0 1 1 0 17a8.5 8.5 0 1 1 0-17z M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5v.7 M12 16.8v.3"
    })

    Shape {
        anchors.centerIn: parent
        width: 24; height: 24
        scale: Math.max(1, root.size) / 24
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: root.color
            strokeWidth: root.stroke * 24 / Math.max(1, root.size)
            fillColor: root.filled ? root.color : "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: root.paths[root.name] || "" }
        }
    }
}
