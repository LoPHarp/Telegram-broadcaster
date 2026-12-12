import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Telegram refused the account itself (spam limit): the mailing was switched off — why and what to do.
ModalPopup {
    id: d
    width: Math.min(540, (parent ? parent.width / Theme.zoom : 1200) - 80)
    readonly property var a: backend.accountAlert
    property bool copied: false
    closePolicy: Popup.CloseOnEscape
    onOpened: copied = false
    onClosed: backend.ackAccountAlert()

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
            Text { text: d.a.title || ""; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
            Item { Layout.fillWidth: true }
            IconBtn { icon: "close"; iconSize: 12; tip: backend.s.close; onClicked: d.close() }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.line }
        ColumnLayout {
            Layout.fillWidth: true; Layout.margins: 16
            spacing: 14
            Text { Layout.fillWidth: true; text: d.a.intro || ""; wrapMode: Text.WordWrap; color: Theme.text
                   font.pixelSize: Theme.fsText; font.family: Theme.font }
            Section { title: backend.s.notice_why; body: d.a.why || "" }
            Section { title: backend.s.notice_what; body: d.a.what || "" }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 6
                Text { Layout.fillWidth: true; text: backend.s.notice_tech; wrapMode: Text.WordWrap; color: Theme.text2
                       font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                Rectangle {
                    Layout.fillWidth: true; implicitHeight: tech.implicitHeight + 14
                    radius: Theme.radius; color: Theme.bg; border.color: Theme.border
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 6; spacing: 8
                        Text { id: tech; Layout.fillWidth: true; text: d.a.tech || ""; wrapMode: Text.WrapAnywhere
                               color: Theme.textMenu; font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
                        Btn { kind: "ghost"; implicitHeight: 22; text: d.copied ? backend.s.notice_copied : backend.s.notice_copy
                              onClicked: { backend.copyText(d.a.tech || ""); d.copied = true } }
                    }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.line }
        RowLayout {
            Layout.fillWidth: true; Layout.margins: 10; spacing: 8
            Btn { text: backend.s.alert_spambot; onClicked: backend.openLink("https://t.me/SpamBot") }
            Item { Layout.fillWidth: true }
            Btn { kind: "primary"; text: backend.s.notice_ok; onClicked: d.close() }
        }
    }
}
