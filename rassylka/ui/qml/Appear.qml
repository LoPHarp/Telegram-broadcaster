import QtQuick

// Put inside any item: whenever that item becomes visible it fades in and settles from 98.5 % scale.
// Only for items whose opacity/scale have no bindings of their own. Off with «Анимации: выкл».
Item {
    id: a
    property int duration: 200
    property bool active: true
    readonly property Item host: parent
    width: 0; height: 0
    Connections {
        target: a.host
        function onVisibleChanged() {
            if (a.host.visible && a.active && Theme.anim) run.restart()
        }
    }
    ParallelAnimation {
        id: run
        NumberAnimation { target: a.host; property: "opacity"; from: 0; to: 1; duration: Theme.d(a.duration); easing.type: Easing.OutCubic }
        NumberAnimation { target: a.host; property: "scale"; from: Theme.animLevel === "full" ? 0.985 : 1; to: 1
                          duration: Theme.d(a.duration); easing.type: Easing.OutCubic }
    }
}
