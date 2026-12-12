import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ModalPopup {
    id: d
    width: Math.min(620, (parent ? parent.width / Theme.zoom : 1200) - 80)
    height: Math.min(640, (parent ? parent.height / Theme.zoom : 900) - 60)
    onOpened: { backend.openAddDialog(); search.text = ""; search.forceActiveFocus() }

    contentItem: ColumnLayout {
        spacing: 0
        RowLayout {
            Layout.fillWidth: true; Layout.preferredHeight: 34; Layout.leftMargin: 14; Layout.rightMargin: 8
            spacing: 6
            Text { text: backend.s.add_title; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
            InfoTip { size: 13; text: backend.s.add_i + "\n\n" + backend.s.chats_limit_i }
            Item { Layout.fillWidth: true }
            IconBtn { icon: "close"; iconSize: 12; tip: backend.s.close; onClicked: d.close() }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.line }
        RowLayout {
            Layout.fillWidth: true; Layout.margins: 10; spacing: 8
            Field {
                id: search
                Layout.fillWidth: true
                icon: "search"; placeholderText: backend.s.add_search
                onTextChanged: backend.setDialogSearch(text)
            }
            Segmented {
                current: backend.dialogFilter; segHeight: 24
                options: [{ key: "all", label: backend.s.filter_all }, { key: "group", label: backend.s.filter_groups },
                          { key: "channel", label: backend.s.filter_channels }]
                onPicked: (k) => backend.setDialogFilter(k)
            }
        }
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.leftMargin: 10; Layout.rightMargin: 10
            color: Theme.bg; border.color: Theme.border; radius: Theme.radius
            ListView {
                id: list
                anchors.fill: parent; anchors.margins: 1
                clip: true
                model: backend.dialogModel
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { width: 6 }
                delegate: Item {
                    width: list.width; height: 40
                    Rectangle { anchors.fill: parent
                                color: model.checked ? Theme.accentSoft : (rm.containsMouse && !model.already ? Theme.hover : "transparent") }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.lineInner }
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 12; spacing: 10
                        opacity: model.already ? 0.5 : 1
                        CheckBoxX { checked: model.checked || model.already; enabled: false; opacity: 1 }
                        Avatar { size: 28; source: model.avatar; initials: model.initials; color: model.color }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 0
                            Text { text: model.title; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true }
                            Text { text: model.membersText + (model.already ? "  ·  " + backend.s.add_already : ""); color: Theme.text2
                                   font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                        }
                        Icon { name: model.kind === "channel" ? "channel" : "group"; size: 15; color: Theme.text2 }
                    }
                    MouseArea { id: rm; anchors.fill: parent; hoverEnabled: true; enabled: !model.already
                                cursorShape: Qt.PointingHandCursor; onClicked: backend.toggleDialog(model.id) }
                }
                Text { anchors.centerIn: parent; visible: backend.dialogsLoading || list.count === 0
                       text: backend.dialogsLoading ? backend.s.add_loading : backend.s.add_empty; color: Theme.text2
                       font.pixelSize: Theme.fs; font.family: Theme.font }
            }
        }
        RowLayout {
            Layout.fillWidth: true; Layout.margins: 10; spacing: 8
            Row {
                visible: backend.channelStats.total + backend.dialogsChecked > 20
                spacing: 6
                Icon { name: "warn"; size: 13; stroke: 2; color: Theme.warn; anchors.verticalCenter: parent.verticalCenter }
                Text { text: backend.s.chats_many; color: Theme.warn; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                       anchors.verticalCenter: parent.verticalCenter }
                InfoTip { size: 13; text: backend.s.chats_limit_i; anchors.verticalCenter: parent.verticalCenter }
            }
            Item { Layout.fillWidth: true }
            Btn { text: backend.s.cancel; onClicked: d.close() }
            Btn { kind: "primary"; text: Theme.tr("add_btn", [backend.dialogsChecked])
                  enabled: backend.dialogsChecked > 0; onClicked: { backend.confirmAdd(); d.close() } }
        }
    }
}
