import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import QtQuick.Layouts

// Layout «Пульт»: a side menu and one page at a time (docs/manual → «Вид окна»).
// Pages: home (Обзор), ads (step 1), chats, schedule (step 2), journal, stats, settings, account, calendar.
// The chat the ad and the schedule belong to is the backend's active tab («Общий текст» or a chat).
Item {
    id: root
    property var act
    property string page: "home"
    readonly property var toolPages: ["settings", "account", "calendar", "stats"]
    readonly property bool compact: width < 1340
    readonly property bool editorPage: page === "ads" || page === "schedule"
    readonly property string centerKind: editorPage ? "editor" : (toolPages.indexOf(page) >= 0 ? page : "other")
    readonly property int step: page === "schedule" ? 1 : 0
    property alias editor: editorArea
    property alias journal: journalPage
    property alias settingsPage: settingsPage
    readonly property int chatId: backend.activeTab.indexOf("ch:") === 0 ? parseInt(backend.activeTab.substring(3)) : 0

    function reroll() {
        if (page === "schedule" && props.diceReady) props.rollDice()
        else backend.reroll()
    }
    function format(k) { if (page === "ads") editorArea.format(k) }
    function showAnnouncement() { go("ads") }
    function goto(p) { go(p) }
    function go(p) {
        if (toolPages.indexOf(p) >= 0) { backend.activateTab(p); page = p; return }
        // leaving a tool page: its tab goes away, the chat or the general text comes back
        if (toolPages.indexOf(page) >= 0) backend.closeTab(page)
        page = p
    }
    function onAction(key) {
        if (key === "bot-on") backend.toggleBot()
        else if (key === "add-chats") act.addChannels()
        else if (key === "spread") { go("schedule"); backend.startSpread() }
        else if (key === "templates") act.templates(false)
        else if (key === "journal-problems") { go("journal"); journalPage.tab = 2 }
        else if (key === "reroll") act.reroll()
        else if (key.indexOf("skip:") === 0) backend.skipRun(parseInt(key.substring(5)))
        else if (key.indexOf("chat:") === 0) { backend.openChannel(parseInt(key.substring(5))); go("schedule") }
        else go(key)
    }
    Connections {
        target: backend
        function onTabActivated(key) {
            if (root.toolPages.indexOf(key) >= 0) root.page = key
            else if (root.toolPages.indexOf(root.page) >= 0 || root.page === "home" || root.page === "journal") root.page = "ads"
        }
    }

    readonly property var nav: [
        { key: "home", icon: "home", label: backend.s.pt_home },
        { key: "ads", icon: "megaphone", label: backend.s.pt_ads, badge: 0 },
        { key: "chats", icon: "channel", label: backend.s.pt_chats, badge: backend.channelStats.total || 0 },
        { key: "schedule", icon: "clock", label: backend.s.pt_schedule },
        { key: "calendar", icon: "calendar", label: backend.s.pt_calendar },
        { key: "journal", icon: "doc", label: backend.s.pt_journal, badge: backend.channelStats.errors || 0, bad: true },
        { key: "stats", icon: "chart", label: backend.s.pt_stats },
        { key: "settings", icon: "sliders", label: backend.s.pt_settings }
    ]
    readonly property var pageInfo: ({
        home: ["pt_home", "pt_home_sub"], ads: ["pt_ads", "pt_ads_sub"], chats: ["pt_chats", "pt_chats_sub"],
        schedule: ["pt_schedule", "pt_schedule_sub"], journal: ["pt_journal", "pt_journal_sub"], stats: ["pt_stats", ""],
        settings: ["pt_settings", ""], account: ["pt_account", ""], calendar: ["pt_calendar", ""] })

    component NavItem: Rectangle {
        id: ni
        property var d: ({})
        readonly property bool cur: root.page === d.key
        Layout.fillWidth: true; implicitHeight: Math.round(36 * Theme.grow); radius: 8
        color: cur ? Theme.accentSoft : (m.containsMouse ? Theme.hover : "transparent")
        Rectangle { visible: ni.cur; width: 3; height: parent.height - 14; radius: 2; color: Theme.accent; x: 0; anchors.verticalCenter: parent.verticalCenter }
        Icon { id: ico; name: ni.d.icon; size: 17; stroke: 1.9; color: ni.cur ? Theme.accent : Theme.text2
               x: root.compact ? (parent.width - width) / 2 : 14; anchors.verticalCenter: parent.verticalCenter }
        Text { visible: !root.compact; anchors.left: ico.right; anchors.leftMargin: 11; anchors.verticalCenter: parent.verticalCenter
               text: ni.d.label; color: ni.cur ? Theme.selText : Theme.text; font.pixelSize: Theme.fsText; font.family: Theme.font
               font.weight: ni.cur ? Font.DemiBold : Font.Normal }
        Rectangle {
            visible: !!ni.d.badge && ni.d.badge > 0
            x: root.compact ? parent.width - width - 4 : parent.width - width - 10
            y: root.compact ? 2 : (parent.height - height) / 2
            width: Math.max(18, bt.implicitWidth + 10); height: 18; radius: 9
            color: ni.d.bad ? Theme.error : Theme.panelHeader; border.color: ni.d.bad ? "transparent" : Theme.border
            Text { id: bt; anchors.centerIn: parent; text: ni.d.badge || ""; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                   color: ni.d.bad ? "white" : Theme.text2 }
        }
        MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: root.go(ni.d.key)
                    onPressed: (e) => { if (e.button === Qt.MiddleButton && ni.d.key !== "home") root.go("home") } }
        Tip { shown: root.compact && m.containsMouse; text: ni.d.label }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        MenuBarX { Layout.fillWidth: true; act: root.act; classic: false }

        Item {
            id: body
            Layout.fillWidth: true; Layout.fillHeight: true
            property real sat: backend.botEnabled ? 0 : -0.85
            Behavior on sat { NumberAnimation { duration: Theme.d(400); easing.type: Easing.InOutQuad } }
            layer.enabled: Theme.shaders && sat < -0.01
            layer.effect: MultiEffect { saturation: body.sat; brightness: body.sat * 0.05 }

            Rectangle { anchors.fill: parent; color: Theme.bg }
            RowLayout {
                anchors.fill: parent; spacing: 0
                // ── side menu
                Rectangle {
                    Layout.fillHeight: true; Layout.preferredWidth: root.compact ? 64 : 236
                    color: Theme.panel
                    Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.line }
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 12; spacing: 4
                        RowLayout {
                            Layout.fillWidth: true; Layout.bottomMargin: 8; spacing: 10
                            Logo { s: 30; Layout.alignment: Qt.AlignVCenter }
                            Text { visible: !root.compact; Layout.fillWidth: true; text: backend.s.app_name; elide: Text.ElideRight
                                   color: Theme.text; font.pixelSize: Theme.fsText + 2; font.weight: Font.Bold; font.family: Theme.font }
                        }
                        // posting on / off
                        Rectangle {
                            Layout.fillWidth: true; Layout.bottomMargin: 8
                            implicitHeight: root.compact ? 34 : botCol.implicitHeight + 18
                            radius: 8; color: Theme.bg; border.color: Theme.border
                            Rectangle { visible: root.compact; width: 10; height: 10; radius: 5; anchors.centerIn: parent
                                        color: backend.botEnabled ? Theme.ok : Theme.warn }
                            ColumnLayout {
                                id: botCol; visible: !root.compact
                                x: 12; y: 9; width: parent.width - 24; spacing: 2
                                RowLayout {
                                    Layout.fillWidth: true
                                    Text { text: backend.s.tb_bot; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; font.weight: Font.DemiBold; Layout.fillWidth: true }
                                    Toggle { checked: backend.botEnabled; onToggled: backend.toggleBot() }
                                }
                                Text { text: backend.botEnabled ? backend.s.tb_bot_on : backend.s.tb_bot_off
                                       color: backend.botEnabled ? Theme.ok : Theme.warn; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                            }
                            MouseArea { visible: root.compact; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: backend.toggleBot() }
                            Tip { shown: false; text: "" }
                        }
                        Repeater { model: root.nav; NavItem { d: modelData } }
                        Item { Layout.fillHeight: true }
                        // account
                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: 46; radius: 8
                            color: root.page === "account" ? Theme.accentSoft : (accMa.containsMouse ? Theme.hover : "transparent")
                            RowLayout {
                                anchors.fill: parent; anchors.leftMargin: root.compact ? 0 : 8; anchors.rightMargin: 8; spacing: 10
                                Item { Layout.fillWidth: root.compact; visible: root.compact }
                                Avatar { size: 28; source: backend.me.avatar || ""; initials: (backend.me.initials || "?").charAt(0); color: "#4A5568" }
                                Item { Layout.fillWidth: root.compact; visible: root.compact }
                                ColumnLayout {
                                    visible: !root.compact; Layout.fillWidth: true; spacing: 0
                                    Text { text: backend.me.name || ""; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true }
                                    Text { text: backend.me.handle || ""; visible: text !== ""; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                                           elide: Text.ElideRight; Layout.fillWidth: true }
                                }
                            }
                            MouseArea { id: accMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.go("account") }
                        }
                    }
                }

                // ── page
                ColumnLayout {
                    Layout.fillWidth: true; Layout.fillHeight: true; spacing: 0
                    // header
                    Rectangle {
                        Layout.fillWidth: true; Layout.preferredHeight: Math.round(64 * Theme.grow); color: Theme.bg
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 24; anchors.rightMargin: 24; spacing: 12
                            ColumnLayout {
                                spacing: 1; Layout.fillWidth: true
                                Text { text: backend.s[root.pageInfo[root.page][0]]; color: Theme.text; font.pixelSize: Theme.fsText + 7
                                       font.weight: Font.Bold; font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true }
                                Text { visible: text !== ""; text: root.pageInfo[root.page][1] !== "" ? backend.s[root.pageInfo[root.page][1]] : ""
                                       color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true }
                            }
                            // next publication
                            Rectangle {
                                visible: root.width > 1500 && !backend.bar.nothing
                                implicitHeight: 28; implicitWidth: nx.implicitWidth + 24; radius: 14; color: Theme.panel; border.color: Theme.border
                                Row { id: nx; anchors.centerIn: parent; spacing: 6
                                    Icon { name: "clock"; size: 13; stroke: 2; color: backend.bar.stopped ? Theme.warn : Theme.info; anchors.verticalCenter: parent.verticalCenter }
                                    Text { text: backend.bar.stopped ? backend.s.status_stopped : (backend.s.next_label + " " + (backend.bar.nextWhen || ""))
                                           color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter } }
                            }
                            Rectangle {
                                implicitHeight: 30; implicitWidth: root.width > 1500 ? 220 : 34; radius: Theme.radius; color: Theme.panel
                                border.color: pMa.containsMouse ? Theme.borderStrong : Theme.border
                                Row { anchors.verticalCenter: parent.verticalCenter; x: 10; spacing: 8
                                      Icon { name: "search"; size: 14; stroke: 2; color: Theme.text2; anchors.verticalCenter: parent.verticalCenter }
                                      Text { visible: root.width > 1500; text: backend.s.cmd_search_ph; color: Theme.text2; font.pixelSize: Theme.fs
                                             font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter } }
                                Text { visible: root.width > 1500; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                                       text: "Ctrl+K"; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
                                MouseArea { id: pMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.act.palette() }
                            }
                            Btn { icon: "bookmark"; text: backend.s.test_saved; compact: root.width < 1500; implicitHeight: 30
                                  enabled: !backend.editor.tooLong && !backend.editor.previewEmpty
                                  onClicked: backend.sendTest() }
                            Btn { visible: root.page === "home"; kind: "primary"; implicitHeight: 30; text: backend.s.pt_ads + "  →"; onClicked: root.go("ads") }
                        }
                    }
                    // step strip: only for the two steps of an announcement
                    Rectangle {
                        visible: root.editorPage
                        Layout.fillWidth: true; Layout.preferredHeight: visible ? Math.round(44 * Theme.grow) : 0; color: Theme.bg
                        Row {
                            x: 24; anchors.verticalCenter: parent.verticalCenter; spacing: 10
                            Repeater {
                                model: [backend.s.step_ad, backend.s.step_schedule]
                                Row {
                                    spacing: 10
                                    Icon { visible: index > 0; name: "chevronRight"; size: 13; stroke: 2; color: Theme.text3; anchors.verticalCenter: parent.verticalCenter }
                                    Rectangle {
                                        implicitWidth: sr.implicitWidth + 22; implicitHeight: 28; radius: 14
                                        readonly property bool cur: root.step === index
                                        color: cur ? Theme.accentSoft : (sm.containsMouse ? Theme.hover : "transparent")
                                        border.color: cur ? Theme.accent : Theme.border
                                        Row { id: sr; anchors.centerIn: parent; spacing: 7
                                            Rectangle { width: 18; height: 18; radius: 9; anchors.verticalCenter: parent.verticalCenter
                                                        color: parent.parent.cur ? Theme.accent : Theme.bg; border.color: Theme.borderStrong
                                                        Text { anchors.centerIn: parent; text: index + 1; font.pixelSize: Theme.fsSmall; font.bold: true; font.family: Theme.font
                                                               color: parent.parent.parent.cur ? Theme.accentText : Theme.text } }
                                            Text { text: modelData; font.pixelSize: Theme.fs; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter
                                                   font.weight: parent.parent.cur ? Font.DemiBold : Font.Normal; color: parent.parent.cur ? Theme.text : Theme.text2 } }
                                        MouseArea { id: sm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                                    onClicked: root.go(index === 0 ? "ads" : "schedule") }
                                    }
                                }
                            }
                            // whose announcement it is
                            Text { anchors.verticalCenter: parent.verticalCenter; leftPadding: 16
                                   text: root.chatId ? backend.selectedTitle : backend.s.tab_general
                                   color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
                        }
                    }

                    // pages
                    Item {
                        id: pages
                        Layout.fillWidth: true; Layout.fillHeight: true
                        readonly property real pad: 24

                        OverviewPage {
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.bottomMargin: 0
                            visible: root.page === "home"
                            onAction: (k) => root.onAction(k)
                            onSendNow: (id, ch) => root.act.sendNow(id, ch)
                        }

                        // step 1
                        RowLayout {
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.topMargin: 6; spacing: 14
                            visible: root.page === "ads"
                            AdLibrary { Layout.fillHeight: true; Layout.preferredWidth: 224; act: root.act }
                            Card {
                                Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                                EditorArea {
                                    id: editorArea
                                    anchors.fill: parent; anchors.margins: 1
                                    onRevertRequested: root.act.revertGeneral()
                                    onRemoveVariantRequested: (i) => root.act.removeVariant(i)
                                    onTemplatesRequested: root.act.templates(false)
                                }
                            }
                            Card {
                                Layout.fillHeight: true; Layout.preferredWidth: Math.max(270, Math.min(340, pages.width * 0.24)); clip: true
                                PreviewPane { anchors.fill: parent; anchors.margins: 1 }
                            }
                        }

                        // step 2
                        RowLayout {
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.topMargin: 6; spacing: 14
                            visible: root.page === "schedule"
                            Card {
                                Layout.fillHeight: true; Layout.preferredWidth: Math.max(380, Math.min(470, pages.width * 0.34)); clip: true
                                ColumnLayout {
                                    anchors.fill: parent; anchors.margins: 1; spacing: 0
                                    // whose schedule: a chat or the common one
                                    RowLayout {
                                        Layout.fillWidth: true; Layout.margins: 10; Layout.bottomMargin: 2; spacing: 8
                                        Text { text: backend.s.pt_for; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
                                        ComboX {
                                            id: scope
                                            Layout.fillWidth: true
                                            textRole: "title"
                                            model: [{ key: "general", title: backend.s.tab_general }].concat(
                                                    backend.tabs.filter(function (t) { return t.kind === "editor" && t.key !== "general" }))
                                            currentIndex: { for (var i = 0; i < model.length; ++i) if (model[i].key === backend.activeTab) return i; return 0 }
                                            onActivated: (i) => backend.activateTab(model[i].key)
                                        }
                                    }
                                    PropertiesPanel { id: props; Layout.fillWidth: true; Layout.fillHeight: true; onBackRequested: root.go("ads") }
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10
                                SpreadBar { Layout.fillWidth: true }
                                RowLayout {
                                    Layout.fillWidth: true; spacing: 8
                                    Btn { icon: "dice"; text: backend.s.spread_btn; implicitHeight: 28; tip: backend.s.spread_btn_tip
                                          visible: !backend.spread.active; onClicked: backend.startSpread() }
                                    Item { Layout.fillWidth: true }
                                }
                                Card { Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                                       PlanCalendar { anchors.fill: parent; anchors.margins: 1; color: "transparent" } }
                            }
                        }

                        ChatsPage {
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.topMargin: 12
                            visible: root.page === "chats"
                            act: root.act
                            onOpenAd: root.go("ads")
                            onOpenSchedule: root.go("schedule")
                        }
                        JournalPage {
                            id: journalPage
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.topMargin: 12
                            visible: root.page === "journal"
                            onSendNowRequested: (id, ch) => root.act.sendNow(id, ch)
                            onSpreadRequested: { root.go("schedule"); backend.startSpread() }
                            onCalendarRequested: root.go("calendar")
                            onExportRequested: root.act.exportJournal()
                        }
                        Card {
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.topMargin: 12
                            visible: root.page === "stats"; clip: true
                            StatsPage { anchors.fill: parent; anchors.margins: 1; visible: parent.visible; onOpenChat: (id) => { backend.showChannel(id) } }
                        }
                        Card {
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.topMargin: 12
                            visible: root.page === "settings"; clip: true
                            SettingsPage { id: settingsPage; anchors.fill: parent; anchors.margins: 1; visible: parent.visible
                                           onExportRequested: root.act.exportSettings(); onImportRequested: root.act.importSettings()
                                           onWarnRequested: (t) => root.act.warn(t) }
                        }
                        Card {
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.topMargin: 12
                            visible: root.page === "account"; clip: true
                            AccountPage { anchors.fill: parent; anchors.margins: 1; visible: parent.visible; onLogoutRequested: root.act.logout() }
                        }
                        Card {
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.topMargin: 12
                            visible: root.page === "calendar"; clip: true
                            BigCalendarPage { anchors.fill: parent; anchors.margins: 1; visible: parent.visible }
                        }
                    }

                    // bottom bar of the two steps: «Далее» is always at the bottom right
                    Rectangle {
                        visible: root.editorPage
                        Layout.fillWidth: true; Layout.preferredHeight: visible ? Math.round(56 * Theme.grow) : 0; color: Theme.panel
                        Rectangle { width: parent.width; height: 1; color: Theme.line }
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 24; anchors.rightMargin: 24; spacing: 10
                            Text { Layout.fillWidth: true; elide: Text.ElideRight; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                                   text: root.step === 0 ? backend.s.pt_step_hint_ad : backend.s.pt_step_hint_sched }
                            Btn { visible: root.step === 1; text: "←  " + backend.s.step_back; implicitHeight: 32; onClicked: root.go("ads") }
                            Btn { visible: root.step === 0; kind: "primary"; implicitHeight: 32; text: backend.s.step_next + "  →"; onClicked: root.go("schedule") }
                            Btn { visible: root.step === 1; kind: "primary"; implicitHeight: 32; icon: "check"; text: backend.s.pt_done; onClicked: root.go("home") }
                        }
                    }
                }
            }
            Rectangle { anchors.fill: parent; visible: !Theme.shaders; color: Theme.bg; opacity: -body.sat * 0.55; z: 5 }
        }
        StatusBarX {
            Layout.fillWidth: true
            onErrorsClicked: { root.go("journal"); journalPage.tab = 2 }
            onSettingsClicked: (sec) => { root.go("settings"); settingsPage.section = sec }
        }
    }
}
