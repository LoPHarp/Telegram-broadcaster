import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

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
        property bool compact: false
        property bool dim: false
        signal clicked()
        signal doubleClicked()
        opacity: dim ? 0.5 : 1
        Layout.fillWidth: true; implicitHeight: Math.round((compact ? 40 : 52) * Theme.grow); radius: 8
        color: cur ? Theme.accentSoft : (m.containsMouse ? Theme.hover : "transparent")
        border.color: cur ? Theme.accent : "transparent"
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 8; spacing: 10
            Rectangle {
                Layout.preferredWidth: it.compact ? 26 : 36; Layout.preferredHeight: it.compact ? 26 : 36; radius: 6; color: Theme.panelHeader; clip: true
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
        MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: it.clicked(); onDoubleClicked: it.doubleClicked() }
    }

    Flickable {
        anchors.fill: parent; anchors.margins: 8; anchors.bottomMargin: 46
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
            // все чаты: у каждого видно, откуда его объявление; выключенные — приглушены (включаются на странице «Чаты»)
            Cap { text: backend.s.ad_chats; Layout.leftMargin: 6; Layout.topMargin: 6 }
            // список чатов прокручивается сам и занимает не больше ~4,5 строк, чтобы шаблоны всегда были на виду
            Flickable {
                id: chatList
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(chatCol.implicitHeight, Math.round(140 * Theme.grow))
                contentHeight: chatCol.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
                layer.enabled: Theme.softLayer
                ScrollBar.vertical: ScrollBar { width: 6; policy: chatList.contentHeight > chatList.height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
                ColumnLayout {
                    id: chatCol
                    width: chatList.width - (chatList.contentHeight > chatList.height ? 8 : 0); spacing: 4
                    Repeater {
                        model: backend.channelModel
                        Item1 {
                            compact: true; dim: !model.enabled
                            cur: root.shownChat === model.id; title: model.title
                            sub: (model.own ? backend.s.label_own : backend.s.ad_from_general) + (model.enabled ? "" : " · " + backend.s.target_off)
                            thumb: model.avatar; icon: "docPlain"
                            onClicked: { backend.activateTab("ch:" + model.id); root.picked() }
                        }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true; Layout.topMargin: 10
                Cap { text: backend.s.tpl_title; Layout.leftMargin: 6; Layout.fillWidth: true }
                Text { text: backend.templates.length; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            }
            Text { visible: backend.templates.length > 0; text: backend.s.tpl_drag_hint; color: Theme.text3; wrapMode: Text.WordWrap
                   font.pixelSize: Theme.fsSmall; font.family: Theme.font; Layout.fillWidth: true; Layout.leftMargin: 6 }
            Repeater {
                model: backend.templates
                Item {
                    id: tile
                    Layout.fillWidth: true; implicitHeight: Math.round(46 * Theme.grow)
                    // шаблон можно взять мышью и перетащить на блок варианта в редакторе — он встанет туда целиком
                    Item1 {
                        id: body
                        property int tplId: modelData.id
                        property string tplName: modelData.name
                        width: tile.width; height: tile.height
                        title: modelData.name; sub: modelData.preview !== "" ? modelData.preview : modelData.filesText
                        thumb: modelData.thumb; icon: "bookmark"
                        Drag.active: dh.active
                        Drag.keys: ["tpl"]
                        Drag.hotSpot.x: 40; Drag.hotSpot.y: height / 2
                        Drag.supportedActions: Qt.CopyAction
                        states: State { when: dh.active; ParentChange { target: body; parent: root.Window.contentItem }
                                        PropertyChanges { target: body; z: 1000; opacity: 0.88; color: Theme.panelHeader; border.color: Theme.accent
                                                          width: 230 } }
                        onDoubleClicked: root.act.templates(false)
                        DragHandler { id: dh; cursorShape: Qt.ClosedHandCursor
                                      onActiveChanged: if (!active) { body.Drag.drop(); body.x = 0; body.y = 0 } }
                    }
                }
            }
            Text { visible: backend.templates.length === 0; text: backend.s.ad_no_templates; color: Theme.text3; wrapMode: Text.WordWrap
                   font.pixelSize: Theme.fsSmall; font.family: Theme.font; Layout.fillWidth: true; Layout.leftMargin: 6 }
        }
    }
    Btn { icon: "plus"; text: backend.s.ad_new_template; anchors.left: parent.left; anchors.right: parent.right
          anchors.bottom: parent.bottom; anchors.margins: 8; implicitHeight: 30
          onClicked: root.act.templates(true) }
}
