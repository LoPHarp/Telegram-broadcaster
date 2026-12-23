import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import QtQuick.Layouts

// Layout «Мессенджер»: a list of chats on the left (like in Telegram), the open chat with its posts as bubbles in the centre.
// «Общий вариант» and «Избранное» (tests) are pinned on top. Changing the announcement and its schedule opens the two steps
// in place of the chat. Calendar, journal, statistics, settings and account are pages opened from the bottom of the list.
Item {
    id: root
    property var act
    property alias menuBar: menuBar
    property alias bigCalendar: bigCal
    property string page: "chat"                // chat | ads | schedule | journal | calendar | stats | settings | account
    property bool fav: false
    property bool infoOn: false
    property string folder: "all"               // all | group | channel | errors | off
    readonly property var toolPages: ["settings", "account", "calendar", "stats"]
    readonly property string centerKind: (page === "ads" || page === "schedule") ? "editor" : (toolPages.indexOf(page) >= 0 ? page : "other")
    readonly property int step: steps.step
    readonly property var editor: steps.editor
    property alias journal: journalPage
    property alias settingsPage: settingsPage
    readonly property int chatId: backend.activeTab.indexOf("ch:") === 0 ? parseInt(backend.activeTab.substring(3)) : 0
    readonly property bool stepPage: page === "ads" || page === "schedule"

    function reroll() {
        if (page === "schedule" && steps.props.diceReady) steps.props.rollDice()
        else backend.reroll()
    }
    function format(k) { if (page === "ads") steps.editor.format(k) }
    function showAnnouncement() { go("ads") }
    function goto(p) { go(p) }
    readonly property string navKey: page + "|" + (fav ? 1 : 0) + "|" + (stepPage || page === "chat" ? backend.activeTab : "")
    function navRestore(key) {
        var a = key.split("|")
        go(a[0]); if (a[2]) backend.activateTab(a[2])
        go(a[0]); fav = a[1] === "1"
    }
    function closeTools() { for (var i = 0; i < toolPages.length; ++i) backend.closeTab(toolPages[i]) }
    function go(p) {
        if (p === "ads" || p === "schedule") { closeTools(); if (fav) { fav = false; backend.activateTab("general") } steps.step = p === "schedule" ? 1 : 0; page = p }
        else if (toolPages.indexOf(p) >= 0) { backend.activateTab(p); page = p }
        else if (p === "journal") { closeTools(); page = "journal" }
        else { closeTools(); page = "chat" }
    }
    function onAction(key) { go(key) }
    Connections {
        target: backend
        function onTabActivated(key) {
            if (root.toolPages.indexOf(key) >= 0) root.page = key
            else {
                root.fav = false
                if (root.toolPages.indexOf(root.page) >= 0 || root.page === "journal") root.page = "chat"
            }
        }
    }
    Connections { target: steps; function onStepChanged() { if (root.stepPage) root.page = steps.step === 1 ? "schedule" : "ads" } }

    function shown(row) {
        if (folder === "group") return row.kind !== "channel"
        if (folder === "channel") return row.kind === "channel"
        if (folder === "errors") return row.error || (!row.enabled && row.subKind === "error")
        if (folder === "off") return !row.enabled
        return true
    }
    readonly property var folders: [
        { key: "all", label: backend.s.filter_all, n: 0 },
        { key: "group", label: backend.s.filter_groups, n: backend.channelStats.groups || 0 },
        { key: "channel", label: backend.s.filter_channels, n: backend.channelStats.channels || 0 },
        { key: "errors", label: backend.s.ms_folder_err, n: backend.channelStats.errors || 0, bad: true },
        { key: "off", label: backend.s.cf_off, n: Math.max(0, (backend.channelStats.total || 0) - (backend.channelStats.active || 0)) }
    ]

    component Pinned: Rectangle {
        id: pn
        property string title: ""
        property string sub: ""
        property string icon: ""
        property color tone: Theme.accent
        property bool cur: false
        signal clicked()
        Layout.fillWidth: true; implicitHeight: Math.round(62 * Theme.grow)
        color: cur ? Theme.accentSoft : (pm.containsMouse ? Theme.hover : "transparent")
        RowLayout { anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 12
            Rectangle { implicitWidth: 44; implicitHeight: 44; radius: 22; color: pn.tone
                        Icon { anchors.centerIn: parent; name: pn.icon; size: 21; stroke: 2; color: "white" } }
            ColumnLayout { spacing: 1; Layout.fillWidth: true
                Text { text: pn.title; color: pn.cur ? Theme.selText : Theme.text; font.pixelSize: Theme.fsText; font.weight: Font.DemiBold; font.family: Theme.font
                       elide: Text.ElideRight; Layout.fillWidth: true }
                Text { text: pn.sub; color: pn.cur ? Theme.selSub : Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                       elide: Text.ElideRight; Layout.fillWidth: true } } }
        MouseArea { id: pm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pn.clicked() }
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
                // ── the list of chats
                Rectangle {
                    Layout.fillHeight: true; Layout.preferredWidth: root.width < 1340 ? 300 : 340; color: Theme.panel
                    Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.line }
                    ColumnLayout {
                        anchors.fill: parent; spacing: 0
                        RowLayout { Layout.fillWidth: true; Layout.margins: 12; Layout.bottomMargin: 8; spacing: 8
                            Field { Layout.fillWidth: true; icon: "search"; placeholderText: backend.s.search; implicitHeight: 32; onTextChanged: backend.setSearch(text); onVisibleChanged: if (!visible) text = "" }
                            IconBtn { icon: "plus"; size: 32; iconSize: 17; framed: true; tip: backend.s.add_channels; onClicked: root.act.addChannels() }
                        }
                        // posting on / off
                        Rectangle {
                            Layout.fillWidth: true; Layout.leftMargin: 12; Layout.rightMargin: 12; Layout.bottomMargin: 8
                            implicitHeight: 40; radius: 10; color: Theme.bg; border.color: Theme.border
                            RowLayout { anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 8
                                Rectangle { width: 8; height: 8; radius: 4; color: backend.botEnabled ? Theme.ok : Theme.warn }
                                Text { Layout.fillWidth: true; text: backend.s.tb_bot + " " + (backend.botEnabled ? backend.s.tb_bot_on : backend.s.tb_bot_off)
                                       color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; elide: Text.ElideRight }
                                Toggle { checked: backend.botEnabled; onToggled: backend.toggleBot() } }
                        }
                        // folders
                        Flickable {
                            Layout.fillWidth: true; Layout.preferredHeight: 34; contentWidth: fr.width; clip: true; boundsBehavior: Flickable.StopAtBounds
                            Row { id: fr; x: 12; spacing: 6
                                Repeater { model: root.folders
                                    Rectangle {
                                        readonly property bool cur: root.folder === modelData.key
                                        implicitHeight: 28; implicitWidth: fl.implicitWidth + 20; radius: 14
                                        color: cur ? Theme.accentSoft : (fm.containsMouse ? Theme.hover : "transparent"); border.color: cur ? Theme.accent : Theme.border
                                        Row { id: fl; anchors.centerIn: parent; spacing: 5
                                            Text { text: modelData.label; color: parent.parent.cur ? Theme.selText : Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter }
                                            Text { visible: modelData.n > 0; text: modelData.n; color: modelData.bad ? Theme.errorText : Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter } }
                                        MouseArea { id: fm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.folder = modelData.key }
                                    } }
                            }
                        }
                        Item { Layout.preferredHeight: 4 }
                        Pinned { title: backend.s.tab_general; sub: Theme.tr("ad_used_n", [(backend.channelStats.total || 0) - (backend.channelStats.ownCount || 0)])
                                 icon: "megaphone"; cur: !root.fav && root.chatId === 0 && root.page !== "journal" && root.toolPages.indexOf(root.page) < 0
                                 onClicked: { root.fav = false; root.go("chat"); backend.activateTab("general") } }
                        Pinned { title: backend.s.ms_saved; sub: backend.s.test_saved; icon: "bookmark"; tone: "#2AABEE"; cur: root.fav && root.page === "chat"
                                 onClicked: { root.go("chat"); root.fav = true } }
                        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.lineInner }
                        ListView {
                            id: list
                            Layout.fillWidth: true; Layout.fillHeight: true
                            clip: true; model: backend.channelModel; boundsBehavior: Flickable.StopAtBounds
                            ScrollBar.vertical: ScrollBar { width: 6 }
                            delegate: Rectangle {
                                id: row
                                readonly property bool ok: root.shown(model)
                                readonly property bool cur: !root.fav && root.chatId === model.id
                                width: list.width; height: ok ? Math.round(64 * Theme.grow) : 0; visible: ok
                                color: cur ? Theme.accentSoft : (rh.hovered ? Theme.hover : "transparent")
                                HoverHandler { id: rh }
                                TapHandler { onTapped: { root.fav = false; if (root.page !== "ads" && root.page !== "schedule") root.go("chat"); backend.openChannel(model.id) } }
                                RowLayout { anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 12
                                    Item { implicitWidth: 44; implicitHeight: 44
                                        Avatar { size: 44; source: model.avatar; initials: model.initials; color: model.color; dim: !model.enabled }
                                        Rectangle { visible: model.subKind === "error"; width: 12; height: 12; radius: 6; color: Theme.error; border.color: Theme.panel; border.width: 2
                                                    anchors.right: parent.right; anchors.bottom: parent.bottom } }
                                    ColumnLayout { spacing: 2; Layout.fillWidth: true
                                        RowLayout { Layout.fillWidth: true
                                            Text { text: model.title; Layout.fillWidth: true; elide: Text.ElideRight; color: row.cur ? Theme.selText : (model.enabled ? Theme.text : Theme.text2)
                                                   font.pixelSize: Theme.fsText; font.weight: Font.DemiBold; font.family: Theme.font }
                                            Text { text: model.nextText; color: row.cur ? Theme.selSub : Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
                                        RowLayout { Layout.fillWidth: true
                                            Text { text: model.sub; Layout.fillWidth: true; elide: Text.ElideRight; font.pixelSize: Theme.fs; font.family: Theme.font
                                                   color: model.subKind === "error" ? Theme.errorText : (row.cur ? Theme.selSub : Theme.text2) }
                                            Rectangle { visible: model.own; implicitWidth: ot.implicitWidth + 10; implicitHeight: 16; radius: 8; color: "transparent"; border.color: Theme.warn
                                                        Text { id: ot; anchors.centerIn: parent; text: backend.s.label_own; color: Theme.warn; font.pixelSize: Theme.fsSmall - 1; font.family: Theme.font } } }
                                    } }
                            }
                            Text { visible: list.count === 0; anchors.centerIn: parent; text: backend.s.no_channels; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
                        }
                        // pages and the account
                        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }
                        RowLayout {
                            Layout.fillWidth: true; Layout.preferredHeight: Math.round(52 * Theme.grow); Layout.leftMargin: 10; Layout.rightMargin: 10; spacing: 2
                            Rectangle { implicitWidth: 38; implicitHeight: 38; radius: 19; color: "transparent"; border.color: root.page === "account" ? Theme.accent : "transparent"; border.width: 2
                                        Avatar { size: 30; anchors.centerIn: parent; source: backend.me.avatar || ""; initials: (backend.me.initials || "?").charAt(0); color: "#4A5568" }
                                        HoverGlow { radius: 19 }
                                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.go("account") } }
                            Item { Layout.fillWidth: true }
                            IconBtn { icon: "calendar"; size: 34; iconSize: 18; tip: backend.s.pt_calendar; active: root.page === "calendar"; onClicked: root.go("calendar") }
                            IconBtn { icon: "doc"; size: 34; iconSize: 18; tip: backend.s.pt_journal; active: root.page === "journal"; dot: backend.unseenErrors > 0; onClicked: root.go("journal") }
                            IconBtn { icon: "chart"; size: 34; iconSize: 18; tip: backend.s.pt_stats; active: root.page === "stats"; onClicked: root.go("stats") }
                            IconBtn { icon: "gear"; size: 34; iconSize: 18; tip: backend.s.settings; active: root.page === "settings"; onClicked: root.go("settings") }
                        }
                    }
                }

                // ── the open page
                Item {
                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumWidth: 0; Layout.preferredWidth: 100
                    RowLayout {
                        anchors.fill: parent; spacing: 0
                        visible: root.page === "chat"
                        ChatView {
                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumWidth: 0; Layout.preferredWidth: 100
                            act: root.act
                            cid: root.fav ? 0 : root.chatId
                            fav: root.fav
                            infoOn: root.infoOn
                            onEditAd: root.go("ads")
                            onEditSchedule: root.go("schedule")
                            onInfoToggled: root.infoOn = !root.infoOn
                        }
                        ChatDetails {
                            visible: root.infoOn && root.chatId !== 0 && !root.fav
                            Layout.fillHeight: true; Layout.preferredWidth: 320; Layout.margins: 12; radius: 10
                            act: root.act
                            onOpenAd: root.go("ads")
                            onOpenSchedule: root.go("schedule")
                        }
                    }
                    // the two steps
                    ColumnLayout {
                        anchors.fill: parent; spacing: 0
                        visible: root.stepPage
                        Rectangle {
                            Layout.fillWidth: true; Layout.preferredHeight: Math.round(52 * Theme.grow); color: Theme.panel
                            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
                            RowLayout { anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; spacing: 10
                                IconBtn { icon: "back"; size: 32; iconSize: 17; tip: backend.s.ms_back; onClicked: root.go("chat") }
                                Text { text: root.chatId ? backend.selectedTitle : backend.s.tab_general; color: Theme.text; font.pixelSize: Theme.fsText + 1; font.weight: Font.Bold; font.family: Theme.font }
                                Item { Layout.fillWidth: true } }
                        }
                        StepsPage {
                            id: steps
                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.topMargin: 8
                            act: root.act
                            showLibrary: false
                            title: ""
                        }
                    }
                    // pages
                    ColumnLayout {
                        anchors.fill: parent; spacing: 0
                        visible: root.page === "journal" || root.toolPages.indexOf(root.page) >= 0
                        Rectangle {
                            Layout.fillWidth: true; Layout.preferredHeight: Math.round(52 * Theme.grow); color: Theme.panel
                            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
                            RowLayout { anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; spacing: 10
                                IconBtn { icon: "back"; size: 32; iconSize: 17; tip: backend.s.ms_back; onClicked: root.go("chat") }
                                Text { text: ({ journal: backend.s.pt_journal, calendar: backend.s.pt_calendar, stats: backend.s.pt_stats, settings: backend.s.pt_settings, account: backend.s.pt_account })[root.page] || ""
                                       color: Theme.text; font.pixelSize: Theme.fsText + 1; font.weight: Font.Bold; font.family: Theme.font }
                                Item { Layout.fillWidth: true } }
                        }
                        Item {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            JournalPage {
                                id: journalPage
                                anchors.fill: parent; anchors.margins: 18
                                visible: root.page === "journal"
                                onSendNowRequested: (id, ch) => root.act.sendNow(id, ch)
                                onAddPostRequested: (id) => root.act.addPost(backend.selectedChannel, id)
                                onSpreadRequested: { root.go("schedule"); backend.startSpread() }
                                onCalendarRequested: root.go("calendar")
                                onExportRequested: root.act.exportJournal()
                            }
                            Card { anchors.fill: parent; anchors.margins: 18; visible: root.page === "calendar"; clip: true
                                   BigCalendarPage { id: bigCal; anchors.fill: parent; anchors.margins: 1; visible: parent.visible } }
                            Card { anchors.fill: parent; anchors.margins: 18; visible: root.page === "stats"; clip: true
                                   StatsPage { anchors.fill: parent; anchors.margins: 1; visible: parent.visible; onOpenChat: (id) => { backend.showChannel(id) } } }
                            Card { anchors.fill: parent; anchors.margins: 18; visible: root.page === "settings"; clip: true
                                   SettingsPage { id: settingsPage; anchors.fill: parent; anchors.margins: 1; visible: parent.visible
                                                  onExportRequested: root.act.exportSettings(); onImportRequested: root.act.importSettings()
                                                  onWarnRequested: (t) => root.act.warn(t) } }
                            Card { anchors.fill: parent; anchors.margins: 18; visible: root.page === "account"; clip: true
                                   AccountPage { anchors.fill: parent; anchors.margins: 1; visible: parent.visible; onLogoutRequested: root.act.logout() } }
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
