import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Чаты» as a table with a panel of the chosen chat on the right (the Pult layout).
Item {
    id: root
    property var act
    signal openAd()
    signal openSchedule()
    property string kindFilter: "all"      // all | group | channel
    property string stateFilter: "all"     // all | active | errors | off
    readonly property int selId: backend.selectedChannel
    readonly property var cols: [0.34, 0.12, 0.12, 0.16, 0.16]

    function shown(row) {
        if (kindFilter !== "all" && row.kind !== kindFilter) return false
        if (stateFilter === "active") return row.enabled && !row.error
        if (stateFilter === "errors") return row.error || (!row.enabled && row.subKind === "error")
        if (stateFilter === "off") return !row.enabled
        return true
    }

    ColumnLayout {
        anchors.fill: parent; spacing: 10
        RowLayout {
            Layout.fillWidth: true; spacing: 10
            Field { id: q; Layout.preferredWidth: 230; icon: "search"; placeholderText: backend.s.search; implicitHeight: 28
                    onTextChanged: backend.setSearch(text) }
            Segmented { segHeight: 28; current: root.kindFilter
                        options: [{ key: "all", label: backend.s.filter_all }, { key: "group", label: backend.s.filter_groups },
                                  { key: "channel", label: backend.s.filter_channels }]
                        onPicked: (k) => root.kindFilter = k }
            Segmented { segHeight: 28; current: root.stateFilter
                        options: [{ key: "all", label: backend.s.filter_all }, { key: "active", label: backend.s.cf_active },
                                  { key: "errors", label: backend.s.cf_errors }, { key: "off", label: backend.s.cf_off }]
                        onPicked: (k) => root.stateFilter = k }
            Item { Layout.fillWidth: true }
            Btn { icon: "check"; text: backend.s.check_chats; implicitHeight: 28; onClicked: root.act.checkChats() }
            Btn { icon: "plus"; kind: "primary"; text: backend.s.add_channels; implicitHeight: 28; onClicked: root.act.addChannels() }
        }
        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 12
            Card {
                Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                Rectangle { id: head; width: parent.width - 2; x: 1; y: 1; height: 30; color: Theme.panelHeader; radius: 9
                    Rectangle { width: parent.width; height: 10; anchors.bottom: parent.bottom; color: parent.color }
                    Row {
                        anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14
                        Repeater {
                            model: [backend.s.col_chat, backend.s.col_ad, backend.s.col_schedule, backend.s.col_next, backend.s.col_state]
                            Text { width: (head.width - 28 - 56) * root.cols[index]; height: head.height; verticalAlignment: Text.AlignVCenter
                                   text: modelData; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.weight: Font.DemiBold; font.family: Theme.font }
                        }
                    }
                }
                ListView {
                    id: list
                    anchors.top: head.bottom; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
                    clip: true; model: backend.channelModel; boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { width: 6 }
                    delegate: Rectangle {
                        id: row
                        readonly property bool ok: root.shown(model)
                        width: list.width; height: ok ? Math.round(46 * Theme.grow) : 0; visible: ok
                        color: root.selId === model.id ? Theme.accentSoft : (rh.hovered ? Theme.rowHover : "transparent")
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.lineInner }
                        HoverHandler { id: rh }
                        TapHandler { onTapped: backend.openChannel(model.id) }
                        Row {
                            anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14
                            readonly property real cw: width - 56
                            Item { width: parent.cw * root.cols[0]; height: row.height
                                Row { anchors.verticalCenter: parent.verticalCenter; spacing: 10; width: parent.width - 8
                                    Avatar { size: 28; source: model.avatar; initials: model.initials; color: model.color; dim: !model.enabled }
                                    Column { width: parent.width - 38; anchors.verticalCenter: parent.verticalCenter
                                        Text { text: model.title; width: parent.width; elide: Text.ElideRight; color: model.enabled ? Theme.text : Theme.text2
                                               font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
                                        Text { text: (model.kind === "channel" ? backend.s.kind_channel : backend.s.kind_group) + " · " + Theme.tr(model.kind === "channel" ? "members_channel" : "members_group", [model.members])
                                               width: parent.width; elide: Text.ElideRight; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font } } } }
                            Item { width: parent.cw * root.cols[1]; height: row.height
                                Text { anchors.verticalCenter: parent.verticalCenter; text: model.own ? backend.s.label_own : backend.s.label_shared
                                       color: model.own ? Theme.warn : Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font } }
                            Item { width: parent.cw * root.cols[2]; height: row.height
                                Text { anchors.verticalCenter: parent.verticalCenter; text: model.schedText; color: model.ownSched ? Theme.warn : Theme.text
                                       font.pixelSize: Theme.fs; font.family: Theme.font } }
                            Item { width: parent.cw * root.cols[3]; height: row.height
                                Text { anchors.verticalCenter: parent.verticalCenter; width: parent.width - 6; elide: Text.ElideRight; text: model.nextText
                                       color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.mono } }
                            Item { width: parent.cw * root.cols[4]; height: row.height
                                Row { anchors.verticalCenter: parent.verticalCenter; spacing: 6; width: parent.width - 6
                                    Rectangle { width: 7; height: 7; radius: 3.5; anchors.verticalCenter: parent.verticalCenter
                                        color: model.subKind === "error" ? Theme.error : model.enabled ? Theme.ok : Theme.text3 }
                                    Text { width: parent.width - 14; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter
                                           text: model.subKind === "error" ? (model.errorText || model.sub) : model.enabled ? backend.s.cf_works : backend.s.ch_off
                                           color: model.subKind === "error" ? Theme.errorText : Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font } } }
                            Item { width: 56; height: row.height
                                Toggle { anchors.centerIn: parent; checked: model.enabled; onToggled: (v) => backend.setChannelEnabled(model.id, v) } }
                        }
                    }
                    Text { visible: list.count === 0; anchors.centerIn: parent; text: backend.s.no_channels; color: Theme.text2
                           font.pixelSize: Theme.fs; font.family: Theme.font }
                }
            }
            // the chosen chat
            Card {
                visible: root.selId !== 0
                Layout.preferredWidth: 330; Layout.fillHeight: true
                readonly property var sel: backend.selectedInfo
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 16; spacing: 12
                    RowLayout {
                        spacing: 10
                        Text { text: backend.selectedTitle; color: Theme.text; font.pixelSize: 15; font.weight: Font.Bold; font.family: Theme.font
                               elide: Text.ElideRight; Layout.fillWidth: true }
                        IconBtn { icon: "close"; size: 24; iconSize: 12; onClicked: backend.activateTab("general") }
                    }
                    RowLayout { Layout.fillWidth: true
                        Text { text: backend.s.cd_publish; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; Layout.fillWidth: true }
                        Toggle { checked: backend.selectedInfo.enabled === true; onToggled: (v) => backend.setChannelEnabled(backend.selectedChannel, v) } }
                    RowLayout { Layout.fillWidth: true
                        ColumnLayout { spacing: 0; Layout.fillWidth: true
                            Text { text: backend.s.cd_delete_prev; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
                            Text { text: backend.s.cd_delete_prev_i; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font; wrapMode: Text.WordWrap; Layout.fillWidth: true } }
                        Toggle { checked: backend.selectedInfo.deletePrevious === true; onToggled: (v) => backend.setDeletePrevious(v) } }
                    Btn { Layout.fillWidth: true; text: backend.s.step_ad + (backend.selectedInfo.own ? " · " + backend.s.label_own : " · " + backend.s.label_shared)
                          icon: "doc"; onClicked: root.openAd() }
                    Btn { Layout.fillWidth: true; text: backend.s.step_schedule; icon: "calendar"; onClicked: root.openSchedule() }
                    Cap { text: backend.s.cd_last }
                    Repeater {
                        id: hist
                        readonly property var rows: { backend.journalChanged; return backend.chatRuns(backend.selectedChannel, 4).filter(function (r) { return !r.future }).reverse() }
                        model: rows
                        RowLayout { Layout.fillWidth: true; spacing: 8
                            Text { text: modelData.when; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.mono; Layout.fillWidth: true; elide: Text.ElideRight }
                            Text { text: modelData.statusText; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                                   color: modelData.status === "error" ? Theme.errorText : Theme.text } }
                    }
                    Item { Layout.fillHeight: true }
                    Btn { Layout.fillWidth: true; kind: "danger"; icon: "trash"; text: backend.s.ch_remove
                          onClicked: root.act.removeChannel(backend.selectedChannel, backend.selectedTitle) }
                }
            }
        }
    }
}
