import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// The announcements in use («Общий вариант» and the chats with their own text) and the saved templates.
Card {
    id: root
    property var act
    signal picked()
    readonly property bool onGeneral: backend.activeTab === "general"
    readonly property int shownChat: backend.activeTab.indexOf("ch:") === 0 ? parseInt(backend.activeTab.substring(3)) : 0

    component Item1: Rectangle {
        id: it
        property bool cur: false
        property string title: ""
        property string sub: ""
        property string thumb: ""
        property string icon: "docPlain"
        signal clicked()
        Layout.fillWidth: true; implicitHeight: Math.round(52 * Theme.grow); radius: 8
        color: cur ? Theme.accentSoft : (m.containsMouse ? Theme.hover : "transparent")
        border.color: cur ? Theme.accent : "transparent"
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 8; spacing: 10
            Rectangle {
                Layout.preferredWidth: 36; Layout.preferredHeight: 36; radius: 6; color: Theme.panelHeader; clip: true
                Image { anchors.fill: parent; source: it.thumb; fillMode: Image.PreserveAspectCrop; visible: it.thumb !== ""; asynchronous: true
                        sourceSize: Qt.size(72, 72) }
                Icon { visible: it.thumb === ""; anchors.centerIn: parent; name: it.icon; size: 16; color: Theme.text2 }
            }
            ColumnLayout {
                spacing: 0; Layout.fillWidth: true
                Text { text: it.title; color: it.cur ? Theme.selText : Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold
                       font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true }
                Text { text: it.sub; color: it.cur ? Theme.selSub : Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                       elide: Text.ElideRight; Layout.fillWidth: true }
            }
        }
        MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: it.clicked() }
    }

    Flickable {
        anchors.fill: parent; anchors.margins: 8
        contentHeight: col.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { width: 6 }
        ColumnLayout {
            id: col
            width: parent.width; spacing: 4
            Cap { text: backend.s.ad_in_use; Layout.leftMargin: 6; Layout.topMargin: 4 }
            Item1 {
                cur: root.onGeneral; title: backend.s.tab_general
                sub: Theme.tr("ad_used_n", [Math.max(0, backend.channelStats.total - backend.channelStats.ownCount)])
                thumb: ""
                onClicked: { backend.activateTab("general"); root.picked() }
            }
            Repeater {
                model: backend.channelModel
                Item1 {
                    visible: model.own
                    Layout.preferredHeight: model.own ? implicitHeight : 0
                    cur: root.shownChat === model.id; title: model.title; sub: backend.s.label_own
                    thumb: model.avatar; icon: "docPlain"
                    onClicked: { backend.activateTab("ch:" + model.id); root.picked() }
                }
            }
            RowLayout {
                Layout.fillWidth: true; Layout.topMargin: 10
                Cap { text: backend.s.tpl_title; Layout.leftMargin: 6; Layout.fillWidth: true }
                Text { text: backend.templates.length; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            }
            Repeater {
                model: backend.templates
                Item1 {
                    title: modelData.name; sub: modelData.preview !== "" ? modelData.preview : modelData.filesText
                    thumb: modelData.thumb; icon: "bookmark"
                    onClicked: root.act.templates(false)
                }
            }
            Text { visible: backend.templates.length === 0; text: backend.s.ad_no_templates; color: Theme.text3; wrapMode: Text.WordWrap
                   font.pixelSize: Theme.fsSmall; font.family: Theme.font; Layout.fillWidth: true; Layout.leftMargin: 6 }
            Btn { icon: "plus"; text: backend.s.ad_new_template; Layout.fillWidth: true; Layout.topMargin: 6; implicitHeight: 28
                  onClicked: root.act.templates(true) }
        }
    }
}
