import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Auto-spread of the planned posts: a proposal (draft) with «Применить / Отмена / Раскидать заново»,
// and «Вернуть как было» after it was applied. Shared by every layout.
Rectangle {
    id: root
    readonly property var sp: backend.spread
    readonly property bool draft: sp.active === true
    readonly property bool canRevert: sp.canRevert === true
    visible: draft || canRevert
    implicitHeight: visible ? col.implicitHeight + 20 : 0
    radius: Theme.radius
    color: draft ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.12) : Theme.panelHeader
    border.color: draft ? Theme.accent : Theme.border
    ColumnLayout {
        id: col
        x: 12; y: 10; width: parent.width - 24; spacing: 4
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            Icon { name: "dice"; size: 15; stroke: 2; color: Theme.accent }
            Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: Theme.fs; font.family: Theme.font; font.weight: Font.DemiBold
                   color: Theme.text; text: root.draft ? (root.sp.title || "") : backend.s.spread_reverted_hint }
            Btn { visible: root.draft; kind: "primary"; implicitHeight: 28; text: backend.s.spread_apply; onClicked: backend.applySpread() }
            Btn { visible: root.draft; implicitHeight: 28; text: backend.s.spread_again; onClicked: backend.startSpread() }
            Btn { visible: root.draft; implicitHeight: 28; text: backend.s.spread_cancel; onClicked: backend.cancelSpread() }
            Btn { visible: !root.draft && root.canRevert; implicitHeight: 28; text: backend.s.spread_revert; onClicked: backend.revertSpread() }
        }
        // who moves where, line by line
        ListView {
            id: moves
            objectName: "spreadMoves"
            visible: root.draft; Layout.fillWidth: true; Layout.topMargin: 2
            readonly property int rowH: Math.round(26 * Theme.grow)
            Layout.preferredHeight: Math.min(3.5, count) * rowH
            clip: true; boundsBehavior: Flickable.StopAtBounds
            layer.enabled: Theme.softLayer
            ScrollBar.vertical: ScrollBar { width: 6 }
            model: root.draft ? root.sp.items : []
            delegate: Row {
                id: mv
                width: ListView.view.width - 10; height: moves.rowH; spacing: 8
                readonly property real part: (width - 20 - 14 - 4 * 8) / 3
                opacity: 0
                transform: Translate { id: sl; x: -14 }
                SequentialAnimation { running: true
                    PauseAnimation { duration: Theme.d(Math.min(index, 8) * 90) }
                    ParallelAnimation { NumberAnimation { target: mv; property: "opacity"; to: 1; duration: Theme.d(220) }
                                        NumberAnimation { target: sl; property: "x"; to: 0; duration: Theme.d(260); easing.type: Easing.OutCubic } } }
                Avatar { size: 20; source: modelData.avatar || ""; initials: modelData.initials; color: modelData.color; anchors.verticalCenter: parent.verticalCenter }
                Text { width: mv.part; elide: Text.ElideRight; text: modelData.channel; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font
                       anchors.verticalCenter: parent.verticalCenter }
                Text { width: mv.part; elide: Text.ElideRight; horizontalAlignment: Text.AlignRight; text: modelData.fromText; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                       anchors.verticalCenter: parent.verticalCenter }
                Icon { name: "right"; size: 14; stroke: 2.2; color: Theme.ok; anchors.verticalCenter: parent.verticalCenter }
                Text { width: mv.part; elide: Text.ElideRight; text: modelData.toText; color: Theme.text; font.weight: Font.DemiBold; font.pixelSize: Theme.fs; font.family: Theme.font
                       anchors.verticalCenter: parent.verticalCenter }
            }
        }
        Text { visible: root.draft; Layout.fillWidth: true; wrapMode: Text.WordWrap; text: backend.s.spread_sub; color: Theme.text2
               font.pixelSize: Theme.fsSmall; font.family: Theme.font }
    }
}
