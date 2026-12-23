import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import QtQuick.Layouts

// Layout «Планировщик»: tabs on top, the plan as a grid «week × chats» (or a month, or a list) and an inspector on the right.
// Tabs: plan, ads (the two steps), stats, settings, account. Calendar = the month view; journal = the list view.
Item {
    id: root
    property var act
    property alias menuBar: menuBar
    property alias bigCalendar: bigCal
    property string tab: "plan"                 // plan | ads | stats | settings | account
    property string view: "week"                // week | month | list
    property string weekStart: mondayOf(new Date())
    property int runId: 0
    property var runSnap: null
    readonly property var toolTabs: ["settings", "account", "stats", "calendar"]
    readonly property bool compact: width < 1340
    readonly property string centerKind: tab === "ads" ? "editor" : (tab === "plan" ? "other" : tab)
    readonly property int step: steps.step
    readonly property var editor: steps.editor
    property alias journal: journalPage
    property alias settingsPage: settingsPage
    readonly property int chatId: backend.activeTab.indexOf("ch:") === 0 ? parseInt(backend.activeTab.substring(3)) : 0

    function mondayOf(d) {
        var x = new Date(d.getFullYear(), d.getMonth(), d.getDate(), 12)
        x.setDate(x.getDate() - ((x.getDay() + 6) % 7))
        return Qt.formatDate(x, "yyyy-MM-dd")
    }
    function shiftWeek(n) {
        var d = new Date(weekStart + "T12:00:00"); d.setDate(d.getDate() + 7 * n); weekStart = Qt.formatDate(d, "yyyy-MM-dd")
    }
    readonly property string periodTitle: {
        var loc = Qt.locale(backend.lang === "ru" ? "ru_RU" : "en_US")
        var a = new Date(weekStart + "T12:00:00"), b = new Date(a.getTime() + 6 * 86400000)
        return a.toLocaleDateString(loc, "d MMM") + " – " + b.toLocaleDateString(loc, "d MMM yyyy")
    }

    function reroll() {
        if (tab === "ads" && steps.step === 1 && steps.props.diceReady) steps.props.rollDice()
        else backend.reroll()
    }
    function format(k) { if (tab === "ads" && steps.step === 0) steps.editor.format(k) }
    function showAnnouncement() { go("ads"); steps.step = 0 }
    function goto(p) { go(p) }
    readonly property string navKey: tab + "|" + (tab === "plan" ? view : "") + "|" + (tab === "ads" ? steps.step : "")
                                     + "|" + (tab === "ads" ? backend.activeTab : "")
    function navRestore(key) {
        var a = key.split("|")
        if (a[0] === "plan") { closeTools(); tab = "plan"; view = a[1] }
        else if (a[0] === "ads") { go("ads"); if (a[3]) backend.activateTab(a[3]); steps.step = parseInt(a[2]) }
        else go(a[0])
    }
    function closeTools() { for (var i = 0; i < toolTabs.length; ++i) backend.closeTab(toolTabs[i]) }
    function go(p) {
        if (p === "ads" || p === "schedule") { closeTools(); tab = "ads"; steps.step = p === "schedule" ? 1 : 0 }
        else if (p === "calendar") { backend.activateTab("calendar"); tab = "plan"; view = "month" }
        else if (p === "stats" || p === "settings" || p === "account") { backend.activateTab(p); tab = p }
        else if (p === "journal") { closeTools(); tab = "plan"; view = "list" }
        else { closeTools(); tab = "plan"; if (p === "home") view = "week" }
    }
    function onAction(key) {
        if (key === "bot-on") backend.toggleBot()
        else if (key === "add-chats") act.addChannels()
        else if (key === "spread") { go("plan"); backend.startSpread() }
        else if (key === "templates") act.templates(false)
        else if (key === "journal-problems") { go("journal"); journalPage.tab = 2 }
        else if (key.indexOf("chat:") === 0) { backend.openChannel(parseInt(key.substring(5))); runId = 0 }
        else go(key)
    }
    Connections {
        target: backend
        function onTabActivated(key) {
            if (key === "calendar") { root.tab = "plan"; root.view = "month" }
            else if (root.toolTabs.indexOf(key) >= 0) root.tab = key
            else if (root.toolTabs.indexOf(root.tab) >= 0) root.tab = "ads"
        }
    }

    component TopTab: Rectangle {
        id: tt
        property string key: ""
        property string label: ""
        property int badge: 0
        readonly property bool cur: root.tab === key
        implicitWidth: tl.implicitWidth + 28; implicitHeight: 34; radius: 8
        color: cur ? Theme.accentSoft : (tm.containsMouse ? Theme.hover : "transparent")
        Row { id: tl; anchors.centerIn: parent; spacing: 6
            Text { text: tt.label; color: tt.cur ? Theme.selText : Theme.text; font.pixelSize: Theme.fsText; font.family: Theme.font
                   font.weight: tt.cur ? Font.DemiBold : Font.Normal; anchors.verticalCenter: parent.verticalCenter }
            Rectangle { visible: tt.badge > 0; width: Math.max(18, bt.implicitWidth + 8); height: 18; radius: 9; color: Theme.error; anchors.verticalCenter: parent.verticalCenter
                        Text { id: bt; anchors.centerIn: parent; text: tt.badge; color: "white"; font.pixelSize: Theme.fsSmall; font.family: Theme.font } } }
        MouseArea { id: tm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.go(tt.key === "plan" ? "plan" : tt.key) }
    }
    component Kpi: Rectangle {
        property string label: ""
        property string value: ""
        property color tone: Theme.text
        implicitWidth: kc.implicitWidth + 28; implicitHeight: 44; radius: 10; color: Theme.panel; border.color: Theme.islandBorder
        Column { id: kc; anchors.centerIn: parent; spacing: 0
            Text { text: parent.parent.label; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            Text { text: parent.parent.value; color: parent.parent.tone; font.pixelSize: Theme.fsText + 2; font.weight: Font.Bold; font.family: Theme.font } }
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

            ColumnLayout {
                anchors.fill: parent; spacing: 0
                // ── top bar
                Rectangle {
                    Layout.fillWidth: true; Layout.preferredHeight: Math.round(52 * Theme.grow); color: Theme.panel
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 20; anchors.rightMargin: 16; spacing: 6
                        Logo { s: 28; Layout.rightMargin: 6 }
                        Text { visible: !root.compact; text: backend.s.app_name; color: Theme.text; font.pixelSize: Theme.fsText + 2; font.weight: Font.Bold
                               font.family: Theme.font; Layout.rightMargin: 14 }
                        TopTab { key: "plan"; label: backend.s.pl_tab_plan; badge: backend.channelStats.errors || 0 }
                        TopTab { key: "ads"; label: backend.s.pt_ads }
                        TopTab { key: "stats"; label: backend.s.pt_stats }
                        Item { Layout.fillWidth: true }
                        Rectangle {
                            visible: !backend.bar.nothing && root.width > 1480
                            implicitHeight: 30; implicitWidth: nx.implicitWidth + 24; radius: 15; color: Theme.bg; border.color: Theme.border
                            Row { id: nx; anchors.centerIn: parent; spacing: 6
                                Icon { name: "clock"; size: 13; stroke: 2; color: backend.bar.stopped ? Theme.warn : Theme.info; anchors.verticalCenter: parent.verticalCenter }
                                Text { text: backend.bar.stopped ? backend.s.status_stopped : (backend.s.next_label + " " + (backend.bar.nextWhen || "") + " " + (backend.bar.nextChannel || ""))
                                       color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter } }
                        }
                        Rectangle {
                            implicitHeight: 30; implicitWidth: 34; radius: Theme.radius; color: Theme.bg; border.color: Theme.border
                            Icon { anchors.centerIn: parent; name: "search"; size: 14; stroke: 2; color: Theme.text2 }
                            HoverGlow { radius: Theme.radius }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.act.palette() }
                            Tip { shown: false; text: "" }
                        }
                        // posting on / off
                        Rectangle {
                            implicitHeight: 30; implicitWidth: bk.implicitWidth + 22; radius: Theme.radius; color: Theme.bg; border.color: Theme.border
                            Row { id: bk; anchors.centerIn: parent; spacing: 8
                                Toggle { checked: backend.botEnabled; anchors.verticalCenter: parent.verticalCenter; onToggled: backend.toggleBot() }
                                Text { text: backend.botEnabled ? backend.s.tb_bot_on : backend.s.tb_bot_off; color: backend.botEnabled ? Theme.ok : Theme.warn
                                       font.pixelSize: Theme.fs; font.weight: Font.Medium; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter } }
                        }
                        Btn { icon: "bookmark"; text: backend.s.test_saved; compact: root.compact; implicitHeight: 30
                              enabled: !backend.editor.tooLong && !backend.editor.previewEmpty; onClicked: backend.sendTest() }
                        IconBtn { icon: "gear"; size: 30; iconSize: 17; tip: backend.s.settings; active: root.tab === "settings"
                                  onClicked: root.go(root.tab === "settings" ? "plan" : "settings") }
                        Rectangle {
                            implicitWidth: 32; implicitHeight: 32; radius: 16; color: "transparent"
                            border.color: root.tab === "account" ? Theme.accent : "transparent"; border.width: 2
                            Avatar { size: 26; anchors.centerIn: parent; source: backend.me.avatar || ""; initials: (backend.me.initials || "?").charAt(0); color: "#4A5568" }
                            HoverGlow { radius: 16 }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.go(root.tab === "account" ? "plan" : "account") }
                        }
                    }
                }
                // posting is off
                Rectangle {
                    visible: !backend.botEnabled
                    Layout.fillWidth: true; Layout.preferredHeight: visible ? 34 : 0; color: Theme.errorBadgeBg
                    RowLayout { anchors.fill: parent; anchors.leftMargin: 20; anchors.rightMargin: 20; spacing: 10
                        Icon { name: "warn"; size: 15; color: Theme.warn }
                        Text { Layout.fillWidth: true; text: backend.s.tb_bot + " " + backend.s.tb_bot_off; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
                        Btn { implicitHeight: 24; text: backend.s.bot_enable; onClicked: backend.toggleBot() } }
                }

                Item {
                    id: pages
                    Layout.fillWidth: true; Layout.fillHeight: true

                    // ── plan
                    RowLayout {
                        anchors.fill: parent; spacing: 0
                        visible: root.tab === "plan"
                        ColumnLayout {
                            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 12; Layout.minimumWidth: 0; Layout.preferredWidth: 100
                            Layout.margins: 20; Layout.rightMargin: 16
                            Flow {
                                Layout.fillWidth: true; spacing: 8
                                IconBtn { visible: root.view === "week"; icon: "left"; size: 28; iconSize: 14; framed: true; tip: backend.s.pl_week_prev; onClicked: root.shiftWeek(-1) }
                                IconBtn { visible: root.view === "week"; icon: "right"; size: 28; iconSize: 14; framed: true; tip: backend.s.pl_week_next; onClicked: root.shiftWeek(1) }
                                Text { text: root.view === "week" ? root.periodTitle : (root.view === "month" ? backend.s.pt_calendar : backend.s.pt_journal)
                                       color: Theme.text; font.pixelSize: Theme.fsText + 5; font.weight: Font.Bold; font.family: Theme.font }
                                Btn { visible: root.view === "week"; text: backend.s.pl_today; implicitHeight: 28; onClicked: root.weekStart = root.mondayOf(new Date()) }
                                Segmented { segHeight: 28; current: root.view
                                            options: [{ key: "week", label: backend.s.pl_week }, { key: "month", label: backend.s.pl_month }, { key: "list", label: backend.s.pl_list }]
                                            onPicked: (k) => root.go(k === "month" ? "calendar" : k === "list" ? "journal" : "home") }
                                Btn { visible: root.view === "week"; icon: "refresh"; text: backend.s.spread_btn; compact: true; implicitHeight: 28; tip: backend.s.spread_btn_tip
                                      onClicked: backend.startSpread() }
                                Btn { icon: "dice"; text: backend.s.reroll_time; compact: true; tip: backend.s.reroll_time; implicitHeight: 28
                                      enabled: backend.schedule.canReroll === true && !backend.schedule.needSelect; onClicked: root.act.reroll() }
                                Btn { icon: "check"; text: backend.s.check_chats; compact: true; implicitHeight: 28; tip: backend.s.check_chats; onClicked: root.act.checkChats() }
                                Btn { icon: "plus"; text: backend.s.post_add; compact: true; tip: backend.s.post_add; implicitHeight: 28; onClicked: root.act.addPost(backend.selectedChannel) }
                                Btn { icon: "plus"; kind: "primary"; text: backend.s.add_channels; implicitHeight: 28; onClicked: root.act.addChannels() }
                            }
                            RowLayout {
                                visible: root.view !== "list"
                                Layout.fillWidth: true; spacing: 10
                                Kpi { label: backend.s.pl_planned; value: String(backend.upcomingModel.count) }
                                Kpi { label: backend.s.pl_sent30; value: String(backend.overview.sent || 0) }
                                Kpi { label: backend.s.pl_errors30; value: String(backend.overview.errors || 0)
                                      tone: (backend.overview.errors || 0) > 0 ? Theme.errorText : Theme.text }
                                Item { Layout.fillWidth: true }
                                Text { visible: root.view === "week" && root.width > 1450; text: backend.s.pl_drag_hint; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                            }
                            SpreadBar { Layout.fillWidth: true }
                            Item {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                WeekGrid {
                                    anchors.fill: parent
                                    visible: root.view === "week"
                                    weekStart: root.weekStart
                                    selRun: root.runId
                                    selChat: root.chatId
                                    onRunPicked: (r) => { root.runId = r.id; root.runSnap = r }
                                    onChatPicked: (cid) => { root.runId = 0; backend.openChannel(cid) }
                                }
                                Card { anchors.fill: parent; visible: root.view === "month"; clip: true
                                       BigCalendarPage { id: bigCal; anchors.fill: parent; anchors.margins: 1; visible: parent.visible } }
                                JournalPage {
                                    id: journalPage
                                    anchors.fill: parent
                                    visible: root.view === "list"
                                    onSendNowRequested: (id, ch) => root.act.sendNow(id, ch)
                                    onAddPostRequested: (id) => root.act.addPost(backend.selectedChannel, id)
                                    onSpreadRequested: { root.go("home"); backend.startSpread() }
                                    onCalendarRequested: root.go("calendar")
                                    onExportRequested: root.act.exportJournal()
                                }
                            }
                        }
                        PlannerInspector {
                            Layout.fillHeight: true; Layout.preferredWidth: root.compact ? 290 : 330
                            act: root.act
                            runId: root.runId; runSnap: root.runSnap; chatId: root.chatId
                            onCloseRun: { root.runId = 0; root.runSnap = null }
                            onAction: (k) => root.onAction(k)
                            onOpenAd: root.go("ads")
                            onOpenSchedule: root.go("schedule")
                        }
                    }

                    StepsPage {
                        id: steps
                        anchors.fill: parent; anchors.topMargin: 8
                        visible: root.tab === "ads"
                        act: root.act
                        title: root.chatId ? backend.selectedTitle : backend.s.tab_general
                    }
                    Card { anchors.fill: parent; anchors.margins: 20; visible: root.tab === "stats"; clip: true
                           StatsPage { anchors.fill: parent; anchors.margins: 1; visible: parent.visible; onOpenChat: (id) => { backend.showChannel(id) } } }
                    Card { anchors.fill: parent; anchors.margins: 20; visible: root.tab === "settings"; clip: true
                           SettingsPage { id: settingsPage; anchors.fill: parent; anchors.margins: 1; visible: parent.visible
                                          onExportRequested: root.act.exportSettings(); onImportRequested: root.act.importSettings()
                                          onWarnRequested: (t) => root.act.warn(t) } }
                    Card { anchors.fill: parent; anchors.margins: 20; visible: root.tab === "account"; clip: true
                           AccountPage { anchors.fill: parent; anchors.margins: 1; visible: parent.visible; onLogoutRequested: root.act.logout() } }
                }
            }
            Rectangle { anchors.fill: parent; visible: !Theme.shaders; color: Theme.bg; opacity: -body.sat * 0.55; z: 5 }
        }
        StatusBarX {
            Layout.fillWidth: true
            onErrorsClicked: root.go("journal")
            onSettingsClicked: (sec) => { root.go("settings"); settingsPage.section = sec }
        }
    }
}
