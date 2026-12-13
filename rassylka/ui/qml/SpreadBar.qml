import QtQuick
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
        Text { visible: root.draft; Layout.fillWidth: true; wrapMode: Text.WordWrap; text: backend.s.spread_sub; color: Theme.text2
               font.pixelSize: Theme.fsSmall; font.family: Theme.font }
    }
}
