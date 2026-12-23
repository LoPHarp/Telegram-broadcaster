import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import QtQuick.Layouts

// Layout «Пульт»: a side menu and one page at a time (GUIDE.md → «The main window»).
// Pages: home (Обзор), ads (step 1), chats, schedule (step 2), journal, stats, settings, account, calendar.
// The chat the ad and the schedule belong to is the backend's active tab («Общий вариант» or a chat).
Item {
    id: root
    property var act
    property alias menuBar: menuBar
    property alias bigCalendar: bigCal
    property string page: "home"
    readonly property var toolPages: ["settings", "account", "calendar", "stats"]
    readonly property bool compact: width < 1340
    readonly property bool editorPage: page === "ads" || page === "schedule"
    readonly property string centerKind: editorPage ? "editor" : (toolPages.indexOf(page) >= 0 ? page : "other")
    // the way of an announcement: where → what → when; the same order as in the menu
    readonly property var steps: ["chats", "ads", "schedule"]
    readonly property bool stepPage: steps.indexOf(page) >= 0
    readonly property int step: page === "schedule" ? 1 : 0
    readonly property var editor: adsStep.editor
    property alias journal: journalPage
    property alias settingsPage: settingsPage
    readonly property int chatId: backend.activeTab.indexOf("ch:") === 0 ? parseInt(backend.activeTab.substring(3)) : 0

    function reroll() {
        if (page === "schedule" && schedStep.props.diceReady) schedStep.props.rollDice()
        else backend.reroll()
    }
    // «назад / вперёд»: the page and, on the two editor pages, the chat
    readonly property string navKey: page + "|" + (editorPage ? backend.activeTab : "")
    function navRestore(key) { var a = key.split("|"); go(a[0]); if (a[1]) backend.activateTab(a[1]) }
    function format(k) { if (page === "ads") adsStep.editor.format(k) }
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
        { key: "home", icon: "home", tone: "#5B9DFF", label: backend.s.pt_home },
        { key: "chats", icon: "group", tone: "#2FB8C6", label: backend.s.pt_chats, badge: backend.channelStats.total || 0 },
        { key: "ads", icon: "megaphone", tone: "#F08A3C", label: backend.s.pt_ads, badge: 0 },
        { key: "schedule", icon: "clock", tone: "#9B7BF5", label: backend.s.pt_schedule },
        { key: "calendar", icon: "calendar", tone: "#E5628F", label: backend.s.pt_calendar },
        { key: "journal", icon: "doc", tone: "#3DB67E", label: backend.s.pt_journal, badge: backend.channelStats.errors || 0, bad: true },
        { key: "stats", icon: "chart", tone: "#D9A62E", label: backend.s.pt_stats },
        { key: "settings", icon: "gear", tone: "#8393AD", label: backend.s.pt_settings }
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
        // every section has a colour of its own
        Rectangle { id: ico; width: 24; height: 24; radius: 7; x: root.compact ? (parent.width - width) / 2 : 11; anchors.verticalCenter: parent.verticalCenter
                    readonly property color tone: ni.d.tone || Theme.accent
                    color: ni.cur ? tone : Qt.rgba(tone.r, tone.g, tone.b, m.containsMouse ? 0.3 : 0.17)
                    Behavior on color { ColorAnimation { duration: Theme.d(140) } }
                    Icon { anchors.centerIn: parent; name: ni.d.icon; size: 15; stroke: 2; color: ni.cur ? "white" : Theme.light ? Qt.darker(ico.tone, 1.25) : ico.tone } }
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
                  }
        Tip { shown: root.compact && m.containsMouse; text: ni.d.label }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        MenuBarX { id: menuBar; Layout.fillWidth: true; act: root.act; classic: false }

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
                            HoverGlow { visible: root.compact; radius: 8 }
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
                            Btn { visible: root.page === "home"; kind: "primary"; implicitHeight: 30; readonly property bool empty: !(backend.channelStats.total > 0)
                                  text: (empty ? backend.s.pt_chats : backend.s.pt_ads) + "  →"; onClicked: root.go(empty ? "chats" : "ads") }
                        }
                    }
                    // step strip: chats → announcement → schedule
                    Rectangle {
                        visible: root.stepPage
                        Layout.fillWidth: true; Layout.preferredHeight: visible ? Math.round(44 * Theme.grow) : 0; color: Theme.bg
                        Row {
                            x: 24; anchors.verticalCenter: parent.verticalCenter; spacing: 10
                            Repeater {
                                model: [backend.s.pt_chats, backend.s.step_ad, backend.s.step_schedule]
                                Row {
                                    spacing: 10
                                    Icon { visible: index > 0; name: "chevronRight"; size: 13; stroke: 2; color: Theme.text3; anchors.verticalCenter: parent.verticalCenter }
                                    Rectangle {
                                        implicitWidth: sr.implicitWidth + 22; implicitHeight: 28; radius: 14
                                        readonly property bool cur: root.page === root.steps[index]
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
                                                    onClicked: root.go(root.steps[index]) }
                                    }
                                }
                            }
                            // whose announcement it is
                            Text { visible: root.editorPage; anchors.verticalCenter: parent.verticalCenter; leftPadding: 16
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

                        AdsStep {
                            id: adsStep
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.topMargin: 6
                            visible: root.page === "ads"
                            act: root.act
                        }
                        ScheduleStep {
                            id: schedStep
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.topMargin: 6
                            visible: root.page === "schedule"
                            onBackRequested: root.go("ads")
                        }

                        ChatsPage {
                            anchors.fill: parent; anchors.margins: pages.pad; anchors.topMargin: 6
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
                            onAddPostRequested: (id) => root.act.addPost(backend.selectedChannel, id)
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
                            BigCalendarPage { id: bigCal; anchors.fill: parent; anchors.margins: 1; visible: parent.visible }
                        }
                    }

                    // bottom bar of the steps: «Далее» is always at the bottom right
                    Rectangle {
                        visible: root.stepPage
                        Layout.fillWidth: true; Layout.preferredHeight: visible ? Math.round(56 * Theme.grow) : 0; color: Theme.panel
                        Rectangle { width: parent.width; height: 1; color: Theme.line }
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 24; anchors.rightMargin: 24; spacing: 10
                            Text { Layout.fillWidth: true; elide: Text.ElideRight; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                                   text: root.page === "chats" ? backend.s.pt_step_hint_chats : root.page === "ads" ? backend.s.pt_step_hint_ad : backend.s.pt_step_hint_sched }
                            Btn { visible: root.page === "ads" && backend.mode === "detailed"; icon: "check"; implicitHeight: 32; text: backend.s.apply_all_channels
                                  onClicked: root.act.applyAll() }
                            Btn { visible: root.page === "ads"; text: "←  " + backend.s.step_back_chats; implicitHeight: 32; onClicked: root.go("chats") }
                            Btn { visible: root.page === "schedule"; text: "←  " + backend.s.step_back; implicitHeight: 32; onClicked: root.go("ads") }
                            Btn { visible: root.page === "chats"; kind: "primary"; implicitHeight: 32; text: backend.s.step_next_ad + "  →"; onClicked: root.go("ads") }
                            Btn { visible: root.page === "ads"; kind: "primary"; implicitHeight: 32; text: backend.s.step_next + "  →"; onClicked: root.go("schedule") }
                            Btn { visible: root.page === "schedule"; kind: "primary"; implicitHeight: 32; icon: "check"; text: backend.s.pt_done; onClicked: root.act.scheduleDone(this) }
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
