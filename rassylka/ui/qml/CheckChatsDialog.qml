import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Проверить чаты»: Telegram's rights of the account in each chat → what would stop the announcement there.
// Nothing is sent; one request per chat.
ModalPopup {
    id: d
    width: Math.min(620, (parent ? parent.width / Theme.zoom : 1200) - 80)
    readonly property var c: backend.chatCheck
    readonly property bool running: c.running === true
    function start() { open(); backend.checkChats() }

    contentItem: ColumnLayout {
        spacing: 0
        RowLayout {
            Layout.fillWidth: true; Layout.preferredHeight: 34; Layout.leftMargin: 14; Layout.rightMargin: 8
            spacing: 8
            Icon { name: "check"; size: 14; stroke: 2; color: Theme.text2 }
            Text { text: backend.s.check_title; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
            Item { Layout.fillWidth: true }
            IconBtn { icon: "close"; iconSize: 12; tip: backend.s.close; onClicked: d.close() }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.line }
        ColumnLayout {
            Layout.fillWidth: true; Layout.margins: 16
            spacing: 10
            Text { Layout.fillWidth: true; text: backend.s.check_intro; wrapMode: Text.WordWrap; color: Theme.text2
                   font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            // summary line: progress while running, then the result
            Text {
                Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: Theme.fs; font.family: Theme.font
                text: d.running ? Theme.tr("check_running", [d.c.done || 0, d.c.total || 0])
                      : d.c.error ? d.c.error
                      : (d.c.total || 0) === 0 ? backend.s.check_empty
                      : (d.c.bad || 0) + (d.c.warn || 0) === 0 ? backend.s.check_all_ok
                      : Theme.tr("check_summary", [d.c.bad || 0, d.c.warn || 0])
                color: d.c.error ? Theme.errorText : (!d.running && (d.c.bad || 0) + (d.c.warn || 0) === 0 && (d.c.total || 0) > 0)
                       ? Theme.ok : Theme.text
            }
            Rectangle {
                Layout.fillWidth: true; Layout.preferredHeight: Math.min(360, Math.max(60, list.contentHeight + 2))
                radius: Theme.radius; color: Theme.bg; border.color: Theme.border
                visible: (d.c.rows || []).length > 0
                ListView {
                    id: list
                    anchors.fill: parent; anchors.margins: 1
                    clip: true
                    model: d.c.rows || []
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { width: 6 }
                    delegate: Rectangle {
                        width: list.width; height: Math.max(40, info.implicitHeight + 16)
                        color: "transparent"
                        Rectangle { width: parent.width; height: 1; color: Theme.lineInner; anchors.bottom: parent.bottom
                                    visible: index < list.count - 1 }
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 10
                            Avatar { size: 24; source: modelData.avatar; initials: modelData.initials; color: modelData.color
                                     dim: !modelData.enabled; Layout.alignment: Qt.AlignVCenter }
                            ColumnLayout {
                                id: info
                                Layout.fillWidth: true; spacing: 2
                                RowLayout {
                                    spacing: 6
                                    Text { text: modelData.title; color: Theme.text; elide: Text.ElideRight; Layout.maximumWidth: 300
                                           font.pixelSize: Theme.fs; font.family: Theme.font }
                                    Text { visible: !modelData.enabled; text: backend.s.check_off; color: Theme.text3
                                           font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                                }
                                Text {
                                    Layout.fillWidth: true; wrapMode: Text.WordWrap
                                    text: modelData.text + (modelData.slow ? " " + modelData.slow : "")
                                    color: modelData.level === "bad" ? Theme.errorText : modelData.level === "warn" ? Theme.warn : Theme.text2
                                    font.pixelSize: Theme.fsSmall; font.family: Theme.font
                                }
                            }
                            Rectangle {
                                width: 8; height: 8; radius: 1; Layout.alignment: Qt.AlignVCenter
                                color: modelData.level === "bad" ? Theme.error : modelData.level === "warn" ? Theme.warn : Theme.ok
                            }
                        }
                    }
                }
            }
            Text { Layout.fillWidth: true; text: backend.s.check_note; wrapMode: Text.WordWrap; color: Theme.text3
                   font.pixelSize: Theme.fsSmall; font.family: Theme.font; visible: !d.running }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.line }
        RowLayout {
            Layout.fillWidth: true; Layout.margins: 10; spacing: 8
            Btn { text: backend.s.check_again; icon: "refresh"; enabled: !d.running; onClicked: backend.checkChats() }
            Item { Layout.fillWidth: true }
            Btn { kind: "primary"; text: backend.s.notice_ok; onClicked: d.close() }
        }
    }
}
