import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// The chat that is open right now: switches, which announcement and schedule it uses, its last posts (Pult, Planner, Messenger).
Card {
    id: root
    property var act
    signal openAd()
    signal openSchedule()
    signal closeRequested()
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 16; spacing: 12
            RowLayout {
                spacing: 10
                Text { text: backend.selectedTitle; color: Theme.text; font.pixelSize: 15; font.weight: Font.Bold; font.family: Theme.font
                       elide: Text.ElideRight; Layout.fillWidth: true }
                IconBtn { icon: "close"; size: 24; iconSize: 12; onClicked: { root.closeRequested(); backend.activateTab("general") } }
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
            Btn { Layout.fillWidth: true; text: backend.s.post_add; icon: "plus"; onClicked: root.act.addPost(backend.selectedChannel) }
            Cap { text: backend.s.cd_last }
            Repeater {
                id: hist
                readonly property var rows: { backend.journalWatch; return backend.chatRuns(backend.selectedChannel, 4).filter(function (r) { return !r.future }).reverse() }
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
