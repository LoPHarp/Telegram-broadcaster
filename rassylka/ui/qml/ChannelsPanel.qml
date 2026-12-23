import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Tool window «Каналы» (REDESIGN §2.3).
Rectangle {
    id: root
    signal addClicked()
    signal removeRequested(int cid, string title)
    color: Theme.panel
    readonly property bool detailed: backend.mode === "detailed"
    property var collapsed: ({})
    property string kindFilter: "all"

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        RowLayout {
            Layout.fillWidth: true; Layout.preferredHeight: 30
            Layout.leftMargin: 12; Layout.rightMargin: 6
            spacing: 2
            Text { text: backend.s.panel_channels; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold
                   font.family: Theme.font }
            InfoTip { size: 13; text: backend.s.chats_limit_i; Layout.leftMargin: 6 }
            Item { Layout.fillWidth: true }
            IconBtn { icon: "plus"; iconSize: 14; tip: backend.s.add_channels; onClicked: root.addClicked() }
            IconBtn {
                icon: "filter"; iconSize: 13; tip: backend.s.filter; active: root.kindFilter !== "all"
                onClicked: filterMenu.popup(0, height + 2)
                MenuX {
                    id: filterMenu; implicitWidth: 160
                    MenuItemX { text: backend.s.filter_all; checkable: true; checked: root.kindFilter === "all"; onTriggered: root.kindFilter = "all" }
                    MenuItemX { text: backend.s.filter_groups; checkable: true; checked: root.kindFilter === "group"; onTriggered: root.kindFilter = "group" }
                    MenuItemX { text: backend.s.filter_channels; checkable: true; checked: root.kindFilter === "channel"; onTriggered: root.kindFilter = "channel" }
                }
            }
        }
        Field {
            Layout.fillWidth: true; Layout.leftMargin: 8; Layout.rightMargin: 8; Layout.bottomMargin: 6
            icon: "search"; placeholderText: backend.s.search
            onTextChanged: backend.setSearch(text); onVisibleChanged: if (!visible) text = ""
        }
        // pinned «Общий текст · шаблон · N»
        Item {
            visible: root.detailed
            Layout.fillWidth: true; Layout.preferredHeight: 26
            Rectangle { anchors.fill: parent; color: backend.activeTab === "general" ? Theme.accentSoft : (genMa.containsMouse ? Theme.hover : "transparent") }
            Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: "docPlain"; size: 14; color: backend.activeTab === "general" ? Theme.selText : Theme.text2 }
            Text { x: 34; anchors.verticalCenter: parent.verticalCenter; text: backend.s.tab_general; font.pixelSize: Theme.fs; font.family: Theme.font
                   color: backend.activeTab === "general" ? Theme.selText : Theme.text }
            Text { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                   text: backend.s.template + " · " + Math.max(0, backend.channelStats.total - backend.channelStats.ownCount)
                   color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            MouseArea { id: genMa; anchors.fill: parent; hoverEnabled: true; onClicked: backend.activateTab("general") }
        }
        ListView {
            id: list
            Layout.fillWidth: true; Layout.fillHeight: true
            clip: true
            model: backend.channelModel
            boundsBehavior: Flickable.StopAtBounds
            add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(220); easing.type: Easing.OutCubic } }
            remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.d(160) } }
            displaced: Transition { NumberAnimation { property: "y"; duration: Theme.d(220); easing.type: Easing.OutCubic } }
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded; width: 6 }
            section.property: "group"
            section.delegate: Item {
                id: sec
                required property string section
                readonly property string kind: section === backend.s.filter_channels ? "channel" : "group"
                width: list.width
                height: root.kindFilter !== "all" && root.kindFilter !== kind ? 0 : 26
                visible: height > 0
                Row {
                    x: 12; y: 4; height: 22; spacing: 4
                    Icon { name: "down"; size: 10; stroke: 2.6; anchors.verticalCenter: parent.verticalCenter
                           rotation: root.collapsed[sec.kind] ? -90 : 0 }
                    Text { text: sec.section; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                           anchors.verticalCenter: parent.verticalCenter }
                }
                Text { anchors.right: parent.right; anchors.rightMargin: 10; y: 4; height: 22; verticalAlignment: Text.AlignVCenter
                       text: sec.kind === "channel" ? backend.channelStats.channels : backend.channelStats.groups
                       color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                HoverGlow {}
                MouseArea { anchors.fill: parent; onClicked: { var c = Object.assign({}, root.collapsed); c[sec.kind] = !c[sec.kind]; root.collapsed = c } }
            }
            delegate: ChannelRow {
                id: rowItem
                width: list.width
                readonly property string kind: model.kind === "channel" ? "channel" : "group"
                collapsed: root.collapsed[kind] === true || (root.kindFilter !== "all" && root.kindFilter !== kind)
                selected: backend.selectedChannel === model.id
                onClicked: backend.openChannel(model.id)
                onToggled: (on) => backend.setChannelEnabled(model.id, on)
                onRemoveRequested: root.removeRequested(model.id, model.title)
                Connections {
                    target: backend
                    function onChannelGlitch(cid) { if (cid === model.id) rowItem.glitch() }
                }
            }
            Text {
                visible: list.count === 0
                anchors.centerIn: parent; width: parent.width - 32
                text: backend.s.no_channels; color: Theme.text2; wrapMode: Text.WordWrap
                horizontalAlignment: Text.AlignHCenter; font.pixelSize: Theme.fs; font.family: Theme.font
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.line }
        RowLayout {
            Layout.fillWidth: true; Layout.preferredHeight: 25
            Layout.leftMargin: 12; Layout.rightMargin: 12
            Text { text: Theme.tr("channels_active", [backend.channelStats.active, backend.channelStats.total])
                   color: backend.channelStats.active > 20 ? Theme.warn : Theme.text2
                   font.pixelSize: Theme.fsSmall; font.family: Theme.font; Layout.fillWidth: true
                   MouseArea { id: actMa; anchors.fill: parent; hoverEnabled: true; enabled: backend.channelStats.active > 20 }
                   Tip { text: backend.s.chats_many + ". " + backend.s.chats_limit_i; shown: actMa.containsMouse } }
            Text { text: Theme.tr("channels_errors", [backend.channelStats.errors])
                   color: backend.channelStats.errors > 0 ? Theme.errorText : Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
        }
    }
}
