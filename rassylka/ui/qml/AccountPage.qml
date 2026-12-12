import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Аккаунт»: who posts, and how the Telegram login is kept on this computer.
Rectangle {
    id: root
    signal logoutRequested()
    color: Theme.bg
    property string pwMode: ""   // "" | "protect" | "unprotect"

    component Hint: Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.text2
                           font.pixelSize: Theme.fsSmall; font.family: Theme.font }

    Flickable {
        anchors.fill: parent
        contentHeight: col.implicitHeight + 40
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { width: 6 }
        ColumnLayout {
            id: col
            x: 24; y: 20; width: Math.min(600, root.width - 48)
            spacing: 14
            Text { text: backend.s.account; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold; font.family: Theme.font }
            Hint { text: backend.s.account_status }
            Rectangle {
                Layout.fillWidth: true; implicitHeight: 76; radius: Theme.radius; color: Theme.panel; border.color: Theme.border
                RowLayout {
                    anchors.fill: parent; anchors.margins: 14; spacing: 12
                    Avatar { size: 48; source: backend.me.avatar || ""; initials: backend.me.initials || "?"; color: "#4A5568" }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 4
                        Text { text: backend.me.name || ""; color: Theme.text; font.pixelSize: 14; font.family: Theme.font }
                        Text { text: backend.settings.premium ? backend.s.premium : backend.s.premium_no
                               color: backend.settings.premium ? Theme.info : Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                    }
                    Btn { kind: "danger"; icon: "logout"; text: backend.s.logout; onClicked: root.logoutRequested() }
                }
            }
            Hint { text: backend.s.tray_hint_i }

            // ── login security
            Text { Layout.topMargin: 10; text: backend.s.sec_title; color: Theme.text; font.pixelSize: 14
                   font.weight: Font.DemiBold; font.family: Theme.font }
            Rectangle {
                Layout.fillWidth: true; implicitHeight: sec.implicitHeight + 28
                radius: Theme.radius; color: Theme.panel
                border.color: backend.sessionProtected ? Theme.border : Theme.warnBorder
                ColumnLayout {
                    id: sec
                    x: 14; y: 14; width: parent.width - 28
                    spacing: 10
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        Icon { name: backend.sessionProtected ? "lock" : "warn"; size: 15; stroke: 2
                               color: backend.sessionProtected ? Theme.ok : Theme.warn }
                        Text { Layout.fillWidth: true; wrapMode: Text.WordWrap
                               text: backend.sessionProtected ? backend.s.sess_protected : backend.s.sess_recommend
                               color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
                    }
                    Hint { text: backend.s.sess_i }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        Text { Layout.fillWidth: true; text: Theme.tr("sess_where", [backend.settings.dataDir || ""])
                               color: Theme.text2; elide: Text.ElideMiddle; font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
                        Btn { kind: "ghost"; icon: "folder"; implicitHeight: 22; text: backend.s.sess_open_folder
                              onClicked: backend.openFolder(backend.settings.dataDir) }
                    }
                    RowLayout {
                        visible: root.pwMode === "" && backend.sessionCanProtect
                        spacing: 8
                        Btn { visible: !backend.sessionProtected; kind: "primary"; icon: "lock"; text: backend.s.sess_protect
                              onClicked: { root.pwMode = "protect"; pw1.text = ""; pw2.text = ""; err.text = ""; pw1.forceActiveFocus() } }
                        Btn { visible: backend.sessionProtected; text: backend.s.sess_unprotect
                              onClicked: { root.pwMode = "unprotect"; pw1.text = ""; err.text = ""; pw1.forceActiveFocus() } }
                    }
                    // password form
                    ColumnLayout {
                        visible: root.pwMode !== ""
                        Layout.fillWidth: true; spacing: 8
                        Field { id: pw1; Layout.preferredWidth: 260; echoMode: TextInput.Password; icon: "lock"
                                placeholderText: backend.s.sess_pw_ph; onAccepted: ok.clicked() }
                        Field { id: pw2; visible: root.pwMode === "protect"; Layout.preferredWidth: 260; echoMode: TextInput.Password
                                icon: "lock"; placeholderText: backend.s.sess_pw2_ph; onAccepted: ok.clicked() }
                        Hint { visible: root.pwMode === "protect"; text: backend.s.sess_warn; color: Theme.warn }
                        Text { id: err; visible: text !== ""; color: Theme.errorText; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                        RowLayout {
                            spacing: 8
                            Btn {
                                id: ok; kind: "primary"
                                text: root.pwMode === "protect" ? backend.s.sess_protect : backend.s.sess_unprotect
                                onClicked: {
                                    if (root.pwMode === "protect") {
                                        if (pw1.text.length < 4) { err.text = backend.s.sess_pw_short; return }
                                        if (pw1.text !== pw2.text) { err.text = backend.s.sess_pw_mismatch; return }
                                        backend.protectSession(pw1.text)
                                    } else backend.unprotectSession(pw1.text)
                                    pw1.text = ""; pw2.text = ""; root.pwMode = ""
                                }
                            }
                            Btn { text: backend.s.cancel; onClicked: root.pwMode = "" }
                        }
                    }
                }
            }
        }
    }
}
