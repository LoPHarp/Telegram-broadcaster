import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Чат отключён»: what happened in plain words, what to do, Telegram's own error text to search for.
ModalPopup {
    id: d
    width: Math.min(520, (parent ? parent.width / Theme.zoom : 1200) - 80)
    readonly property var items: backend.notices
    property int cur: 0
    readonly property var n: items[Math.min(cur, items.length - 1)] || ({})
    property bool copied: false
    closePolicy: Popup.CloseOnEscape
    onOpened: { cur = 0; copied = false }
    onClosed: backend.ackNotices()

    component Section: ColumnLayout {
        property string title: ""
        property string body: ""
        visible: body !== ""
        Layout.fillWidth: true
        spacing: 4
        Text { text: parent.title; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.weight: Font.Medium; font.family: Theme.font }
        Text { Layout.fillWidth: true; text: parent.body; wrapMode: Text.WordWrap; color: Theme.text
               font.pixelSize: Theme.fs; font.family: Theme.font; lineHeight: 1.15 }
    }

    contentItem: ColumnLayout {
        spacing: 0
        RowLayout {
            Layout.fillWidth: true; Layout.preferredHeight: 34; Layout.leftMargin: 14; Layout.rightMargin: 8
            spacing: 8
            Rectangle { width: 8; height: 8; radius: 1; color: Theme.error }
            Text { text: d.items.length > 1 ? Theme.tr("notice_title_n", [d.items.length]) : backend.s.notice_title
                   color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
            Item { Layout.fillWidth: true }
            Row {
                visible: d.items.length > 1; spacing: 2
                IconBtn { icon: "left"; size: 20; iconSize: 11; enabled: d.cur > 0; onClicked: { d.cur--; d.copied = false } }
                Text { text: (d.cur + 1) + " / " + d.items.length; color: Theme.text2; font.pixelSize: Theme.fsSmall
                       font.family: Theme.mono; anchors.verticalCenter: parent.verticalCenter }
                IconBtn { icon: "right"; size: 20; iconSize: 11; enabled: d.cur < d.items.length - 1; onClicked: { d.cur++; d.copied = false } }
            }
            IconBtn { icon: "close"; iconSize: 12; tip: backend.s.close; onClicked: d.close() }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.line }
        ColumnLayout {
            Layout.fillWidth: true; Layout.margins: 16
            spacing: 14
            Text { Layout.fillWidth: true; text: d.n.intro || ""; wrapMode: Text.WordWrap; color: Theme.text
                   font.pixelSize: Theme.fsText; font.family: Theme.font }
            Section { title: backend.s.notice_why; body: d.n.why || "" }
            Section { title: backend.s.notice_what; body: d.n.what || "" }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 6
                Text { Layout.fillWidth: true; text: backend.s.notice_tech; wrapMode: Text.WordWrap; color: Theme.text2
                       font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                Rectangle {
                    Layout.fillWidth: true; implicitHeight: tech.implicitHeight + 14
                    radius: Theme.radius; color: Theme.bg; border.color: Theme.border
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 6; spacing: 8
                        Text { id: tech; Layout.fillWidth: true; text: d.n.tech || ""; wrapMode: Text.WrapAnywhere
                               color: Theme.textMenu; font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
                        Btn { kind: "ghost"; implicitHeight: 22; text: d.copied ? backend.s.notice_copied : backend.s.notice_copy
                              onClicked: { backend.copyText(d.n.tech || ""); d.copied = true } }
                    }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.line }
        RowLayout {
            Layout.fillWidth: true; Layout.margins: 10; spacing: 8
            Btn { kind: "danger"; text: backend.s.notice_remove
                  onClicked: { var id = d.n.id; backend.removeChannel(id); if (d.items.length <= 1) d.close() } }
            Item { Layout.fillWidth: true }
            Btn { text: backend.s.notice_enable
                  onClicked: { var id = d.n.id; backend.setChannelEnabled(id, true); if (d.items.length <= 1) d.close() } }
            Btn { kind: "primary"; text: backend.s.notice_ok; onClicked: d.close() }
        }
    }
}
