import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// 30 px: logo, menus, «Поиск каналов и команд» (Ctrl+K), account.
Rectangle {
    id: root
    property var act
    property bool classic: true      // other layouts have no Channels / Journal panels to toggle
    implicitHeight: 30
    color: Theme.panel
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }

    component TopMenu: Item {
        id: tm
        property string title: ""
        default property alias items: menu.contentData
        implicitWidth: lbl.implicitWidth + 20; implicitHeight: 24
        Rectangle { anchors.fill: parent; radius: Theme.radius; color: menu.opened ? Theme.accentSoft : (ma.containsMouse ? Theme.hover : "transparent") }
        Text { id: lbl; anchors.centerIn: parent; text: tm.title; color: Theme.textMenu; font.pixelSize: Theme.fs; font.family: Theme.font }
        MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: menu.opened ? menu.close() : menu.popup(0, tm.height + 3) }
        MenuX { id: menu }
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 8; anchors.rightMargin: 8
        spacing: 2
        IconBtn { objectName: "navBack"; icon: "left"; size: 24; iconSize: 14; tip: backend.s.nav_back
                  enabled: !!root.act && root.act.canBack; onClicked: root.act.back() }
        IconBtn { objectName: "navForward"; icon: "right"; size: 24; iconSize: 14; tip: backend.s.nav_forward
                  enabled: !!root.act && root.act.canForward; onClicked: root.act.forward() }
        Row {
            spacing: 8
            Layout.leftMargin: 4; Layout.rightMargin: 12
            Rectangle {
                width: 18; height: 18; radius: Theme.radius; color: Theme.accent
                anchors.verticalCenter: parent.verticalCenter
                Icon { anchors.centerIn: parent; name: "megaphone"; size: 11; stroke: 2.6; color: "white" }
            }
            Text { text: "Rassylka"; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font
                   anchors.verticalCenter: parent.verticalCenter }
        }
        TopMenu {
            title: backend.s.menu_file
            MenuItemX { text: backend.s.add_channels; onTriggered: root.act.addChannels() }
            MenuItemX { text: backend.s.test_saved; enabled: !backend.editor.tooLong && !backend.editor.previewEmpty; onTriggered: backend.sendTest() }
            MenuSep { }
            MenuItemX { text: backend.s.menu_export; onTriggered: root.act.exportSettings() }
            MenuItemX { text: backend.s.menu_import; onTriggered: root.act.importSettings() }
            MenuItemX { text: backend.s.menu_export_csv; onTriggered: root.act.exportJournal() }
            MenuSep { }
            MenuItemX { text: backend.s.menu_tray; enabled: appEnv.trayAvailable; onTriggered: root.act.toTray() }
            MenuItemX { text: backend.s.menu_logout; onTriggered: root.act.logout() }
            MenuSep { }
            MenuItemX { text: backend.s.menu_quit; shortcutText: "Ctrl+Q"; onTriggered: backend.quit() }
        }
        TopMenu {
            title: backend.s.menu_edit
            MenuItemX { text: backend.s.fmt_bold; shortcutText: "Ctrl+B"; onTriggered: root.act.format("bold") }
            MenuItemX { text: backend.s.fmt_italic; shortcutText: "Ctrl+I"; onTriggered: root.act.format("italic") }
            MenuItemX { text: backend.s.fmt_link; onTriggered: root.act.format("link") }
            MenuSep { }
            MenuItemX { text: backend.s.tpl_menu; onTriggered: root.act.templates(false) }
            MenuItemX { text: backend.s.tpl_save_cmd; onTriggered: root.act.templates(true) }
            MenuSep { }
            MenuItemX { text: backend.s.revert_general; enabled: root.act.canRevert; onTriggered: root.act.revertGeneral() }
            MenuItemX { text: backend.s.apply_all_channels; enabled: backend.mode === "detailed"; onTriggered: root.act.applyAll() }
        }
        TopMenu {
            title: backend.s.menu_view
            MenuItemX { visible: root.classic; height: visible ? implicitHeight : 0; text: backend.s.view_channels; checkable: true; checked: backend.layout.channelsOn; onTriggered: backend.setLayout("channelsOn", !backend.layout.channelsOn) }
            MenuItemX { visible: root.classic; height: visible ? implicitHeight : 0; text: backend.s.view_journal; checkable: true; checked: backend.layout.journalOn; onTriggered: backend.setLayout("journalOn", !backend.layout.journalOn) }
            MenuSep { visible: root.classic; height: visible ? implicitHeight : 0 }
            MenuItemX { text: backend.s.zoom_in; shortcutText: "Ctrl+="; onTriggered: backend.zoomStep(1) }
            MenuItemX { text: backend.s.zoom_out; shortcutText: "Ctrl+−"; onTriggered: backend.zoomStep(-1) }
            MenuItemX { text: backend.s.zoom_reset; shortcutText: "Ctrl+0"; onTriggered: backend.zoomReset() }
            MenuSep { }
            MenuItemX { text: backend.s.big_calendar_title; onTriggered: backend.activateTab("calendar") }
            MenuItemX { text: backend.s.menu_stats; onTriggered: backend.activateTab("stats") }
            MenuItemX { text: backend.s.settings; onTriggered: backend.activateTab("settings") }
        }
        TopMenu {
            title: backend.s.menu_mailing
            MenuItemX { text: backend.botEnabled ? backend.s.bot_disable : backend.s.bot_enable; onTriggered: backend.toggleBot() }
            MenuItemX { text: backend.s.post_add_menu; onTriggered: root.act.addPost(backend.selectedChannel) }
            MenuItemX { text: backend.s.reroll_time; enabled: backend.schedule.canReroll === true && !backend.schedule.needSelect; onTriggered: root.act.reroll() }
            MenuItemX { text: backend.s.check_chats; onTriggered: root.act.checkChats() }
        }
        TopMenu {
            title: backend.s.menu_help
            MenuItemX { text: backend.s.help_how; onTriggered: root.act.howItWorks() }
            MenuItemX { text: backend.s.help_logs; onTriggered: backend.openLogs() }
            MenuSep { }
            MenuItemX { text: backend.s.help_about; onTriggered: root.act.about() }
        }
        Item {
            id: gap
            Layout.fillWidth: true; Layout.fillHeight: true
            // centred on the window, never over the menus or the account button
            Rectangle {
                readonly property real half: Math.min(root.width / 2 - gap.x - 8, gap.x + 8 + gap.width - root.width / 2) - 10
                x: root.width / 2 - width / 2 - gap.x - 8
                anchors.verticalCenter: parent.verticalCenter
                width: Math.min(420, 2 * half); height: 22; radius: Theme.radius
                color: Theme.bg; border.color: searchMa.containsMouse ? Theme.borderStrong : Theme.border
                visible: width > 160
                Row {
                    anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                    Icon { name: "search"; size: 13; stroke: 2; color: Theme.text2; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: backend.s.cmd_search_ph; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                           anchors.verticalCenter: parent.verticalCenter }
                }
                Text { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                       text: "Ctrl+K"; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
                MouseArea { id: searchMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.IBeamCursor; onClicked: root.act.palette() }
            }
        }
        IconBtn { objectName: "gear"; icon: "gear"; size: 24; iconSize: 15; tip: backend.s.settings; Layout.rightMargin: 2
                  active: backend.activeTab === "settings"; onClicked: backend.activateTab("settings") }
        Item {
            implicitWidth: accRow.implicitWidth + 12; implicitHeight: 24
            Rectangle { anchors.fill: parent; radius: Theme.radius; color: accMenu.opened ? Theme.accentSoft : (accMa.containsMouse ? Theme.hover : "transparent") }
            Row {
                id: accRow; anchors.centerIn: parent; spacing: 8
                Avatar { size: 20; source: backend.me.avatar || ""; initials: (backend.me.initials || "?").charAt(0); color: "#4A5568"
                         anchors.verticalCenter: parent.verticalCenter }
                Text { text: backend.me.name || ""; color: Theme.textMenu; font.pixelSize: Theme.fs; font.family: Theme.font
                       anchors.verticalCenter: parent.verticalCenter }
            }
            MouseArea { id: accMa; anchors.fill: parent; hoverEnabled: true; onClicked: accMenu.popup(parent.width - accMenu.width, parent.height + 3) }
            MenuX {
                id: accMenu
                implicitWidth: 180
                MenuItemX { text: backend.s.account; onTriggered: backend.activateTab("account") }
                MenuItemX { text: backend.s.logout; danger: true; onTriggered: root.act.logout() }
            }
        }
    }
}
