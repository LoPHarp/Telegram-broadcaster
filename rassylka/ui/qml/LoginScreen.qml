import QtQuick
import QtQuick.Controls

Item {
    id: root
    property alias card: card
    signal forgetRequested()

    LangSwitch { anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 14; fontSize: Theme.fs }
    Text { visible: backend.demo; anchors.left: parent.left; anchors.top: parent.top; anchors.margins: 14
           text: backend.s.demo_badge; color: Theme.warn; font.pixelSize: Theme.fsSmall; font.bold: true; font.family: Theme.font }

    Rectangle {
        id: card
        anchors.centerIn: parent
        width: 400; height: col.implicitHeight + 56
        radius: Theme.radius; color: Theme.panel; border.color: Theme.borderStrong
        Column {
            id: col
            anchors.centerIn: parent
            width: parent.width - 56
            spacing: 18
            Row {
                spacing: 10
                Rectangle { width: 22; height: 22; radius: Theme.radius; color: Theme.accent; anchors.verticalCenter: parent.verticalCenter
                            Icon { anchors.centerIn: parent; name: "megaphone"; size: 13; stroke: 2.6; color: "white" } }
                Text { text: backend.loginState === "locked" ? backend.s.sess_unlock_title
                             : backend.loginState === "offline" ? backend.s.login_offline_title
                             : backend.loginState === "noapi" ? backend.s.api_title : backend.s.login_title
                       color: Theme.text; font.pixelSize: 16; font.weight: Font.DemiBold; font.family: Theme.font
                       anchors.verticalCenter: parent.verticalCenter }
            }
            // why the login screen is back: the login was reset from the phone, the account was blocked
            Rectangle {
                visible: backend.loginNotice !== ""
                width: parent.width; implicitHeight: noticeText.implicitHeight + 16
                radius: Theme.radius; color: "transparent"; border.color: Theme.warnBorder
                Text { id: noticeText; anchors.fill: parent; anchors.margins: 8; wrapMode: Text.WordWrap
                       text: backend.loginNotice; color: Theme.warn; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                       lineHeight: 1.15 }
            }
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 232; height: 232; radius: Theme.radius; color: Theme.bg; border.color: Theme.border
                visible: backend.loginState === "qr" || backend.loginState === "connecting"
                Image {
                    anchors.centerIn: parent; width: 212; height: 212
                    source: backend.qrSource; cache: false; smooth: false
                    visible: backend.loginState === "qr"
                    opacity: status === Image.Ready ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: Theme.d(200) } }
                }
                BusyIndicator { anchors.centerIn: parent; running: backend.loginState === "connecting"; width: 32; height: 32 }
            }
            Column {
                visible: backend.loginState === "qr" || backend.loginState === "connecting"
                spacing: 6
                Repeater {
                    model: [backend.s.login_step1, backend.s.login_step2, backend.s.login_step3]
                    Row { spacing: 8
                        Text { text: (index + 1) + "."; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.mono }
                        Text { text: modelData; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font } }
                }
            }
            Row {
                visible: backend.loginState === "qr"
                spacing: 6
                Icon { name: "refresh"; size: 13; stroke: 2; color: Theme.info; anchors.verticalCenter: parent.verticalCenter
                       RotationAnimation on rotation { from: 0; to: 360; duration: 2400; loops: Animation.Infinite; running: Theme.anim } }
                Text { text: backend.s.login_refresh; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            }
            Text { visible: backend.demo && backend.loginState === "qr"; width: parent.width; wrapMode: Text.WordWrap
                   text: backend.s.login_demo; color: Theme.warn; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            // the app's own password (protected login)
            Column {
                visible: backend.loginState === "locked"
                width: parent.width; spacing: 10
                Text { width: parent.width; wrapMode: Text.WordWrap; text: backend.s.sess_unlock_hint; color: Theme.text2
                       font.pixelSize: Theme.fs; font.family: Theme.font }
                Field { id: appPw; width: parent.width; echoMode: TextInput.Password; icon: "lock"
                        placeholderText: backend.s.sess_pw_ph; onAccepted: backend.unlockSession(text)
                        onVisibleChanged: if (visible) forceActiveFocus() }
                Text { visible: backend.loginError !== ""; text: backend.loginError; color: Theme.errorText
                       font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                Btn { width: parent.width; kind: "primary"; text: backend.s.sess_unlock_btn; onClicked: backend.unlockSession(appPw.text) }
                Text {
                    text: backend.s.sess_forgot; color: fgMa.containsMouse ? Theme.text : Theme.text2
                    font.pixelSize: Theme.fsSmall; font.family: Theme.font; font.underline: true
                    MouseArea { id: fgMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: root.forgetRequested() }
                }
            }
            // 2FA cloud password
            Column {
                visible: backend.loginState === "password"
                width: parent.width; spacing: 10
                Text { width: parent.width; wrapMode: Text.WordWrap; text: backend.s.login_password; color: Theme.text
                       font.pixelSize: Theme.fs; font.family: Theme.font }
                Field { id: pw; width: parent.width; echoMode: TextInput.Password; placeholderText: backend.s.login_password_ph
                        onAccepted: backend.submitPassword(text) }
                Text { visible: backend.loginError !== ""; text: backend.loginError; color: Theme.errorText; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                Btn { width: parent.width; kind: "primary"; text: backend.s.login_password_btn; onClicked: backend.submitPassword(pw.text) }
            }
            // no network at startup: the app keeps trying by itself
            Column {
                id: offline
                visible: backend.loginState === "offline"
                width: parent.width; spacing: 10
                property int secsLeft: 0
                function tick() { offline.secsLeft = Math.max(0, Math.ceil((backend.loginRetryAt - Date.now()) / 1000)) }
                Timer { interval: 500; repeat: true; triggeredOnStart: true; running: offline.visible; onTriggered: offline.tick() }
                Text { width: parent.width; wrapMode: Text.WordWrap; text: backend.s.login_offline; color: Theme.text
                       font.pixelSize: Theme.fs; font.family: Theme.font; lineHeight: 1.15 }
                Row {
                    spacing: 8
                    BusyIndicator { width: 18; height: 18; running: offline.visible; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: Theme.tr("login_retry_in", [offline.secsLeft]); color: Theme.text2; font.pixelSize: Theme.fsSmall
                           font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter }
                }
                Btn { width: parent.width; kind: "primary"; icon: "refresh"; text: backend.s.login_retry_now
                      onClicked: backend.retryConnect() }
                Text { width: parent.width; wrapMode: Text.WrapAnywhere; text: backend.loginError; color: Theme.text3
                       font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
            }
            // no API keys yet: typed here once, saved into the data folder's .env
            Column {
                id: keys
                visible: backend.loginState === "noapi"
                width: parent.width; spacing: 10
                property string err: ""
                function save() { keys.err = backend.saveApiKeys(apiId.text, apiHash.text) }
                Text { width: parent.width; wrapMode: Text.WordWrap; text: backend.s.login_no_api; color: Theme.text
                       font.pixelSize: Theme.fs; font.family: Theme.font; lineHeight: 1.15 }
                Btn { width: parent.width; icon: "link"; text: backend.s.api_open_site; onClicked: backend.openLink("https://my.telegram.org/apps") }
                // the address itself can be selected and copied, e.g. to open it on the phone
                TextEdit { width: parent.width; readOnly: true; selectByMouse: true; horizontalAlignment: TextEdit.AlignHCenter
                           text: "https://my.telegram.org/apps"; color: Theme.info; font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
                Field { id: apiId; width: parent.width; monoFont: true; placeholderText: backend.s.api_id_ph
                        onAccepted: apiHash.forceActiveFocus() }
                Field { id: apiHash; width: parent.width; monoFont: true; placeholderText: backend.s.api_hash_ph
                        onAccepted: keys.save() }
                Text { visible: keys.err !== ""; width: parent.width; wrapMode: Text.WordWrap; text: keys.err
                       color: Theme.errorText; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                Btn { width: parent.width; kind: "primary"; text: backend.s.api_save; onClicked: keys.save() }
                Text { width: parent.width; wrapMode: Text.WordWrap; text: backend.s.api_where; color: Theme.text2
                       font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            }
            Text {
                visible: backend.loginState === "error"
                width: parent.width; wrapMode: Text.WordWrap
                text: Theme.tr("login_error", [backend.loginError])
                color: Theme.errorText; font.pixelSize: Theme.fs; font.family: Theme.font
            }
        }
    }
}
