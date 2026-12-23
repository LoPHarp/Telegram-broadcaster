import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs

ApplicationWindow {
    id: win
    width: 1440; height: 900
    minimumWidth: 1280; minimumHeight: 760
    visible: true
    title: backend.s.app_name + (backend.demo ? "  —  " + backend.s.demo_badge : "")
    color: Theme.bg
    font.family: Theme.font
    font.pixelSize: Theme.fs

    property string shown: "login"
    Binding { target: Theme; property: "font"; value: appEnv.fontFamily }
    Binding { target: Theme; property: "mono"; value: appEnv.monoFamily }
    Binding { target: Theme; property: "autoSimple"; value: appEnv.autoSimpleAnimations }
    Binding { target: Theme; property: "shaders"; value: !appEnv.software }
    Binding { target: Theme; property: "hidpi"; value: Screen.devicePixelRatio > 1 }
    Binding { target: Theme; property: "animSetting"; value: backend.settings.animations || "full" }
    Binding { target: Theme; property: "accent"; value: backend.settings.accent || "#2F6BEB" }
    Binding { target: Theme; property: "themeName"; value: backend.settings.theme || "dark" }
    Binding { target: Theme; property: "fontScale"; value: ({ small: 0.92, normal: 1.0, large: 1.12, xl: 1.25 })[backend.settings.fontSize || "normal"] || 1.0 }
    Binding { target: Theme; property: "compact"; value: backend.settings.density === "compact" }
    Binding { target: Theme; property: "strings"; value: backend.s }
    Binding { target: Theme; property: "zoom"; value: backend.zoom }
    // the main window of the chosen layout (Settings → Appearance → Window layout): Pult, Planner, Messenger, Classic;
    // every layout offers the same small interface: act, editor, journal, settingsPage, step, centerKind,
    // reroll(), format(), showAnnouncement(), goto(page)
    readonly property var mainScreen: shellLoader.item
    property bool splashDone: false
    property bool shattering: false
    property bool trayHintShown: false

    // «назад / вперёд», as in a browser: every change of page or chat is remembered
    property var navPast: []
    property var navAhead: []
    property string navHere: ""
    readonly property string navKey: mainScreen && shown === "main" && mainScreen.navKey !== undefined ? mainScreen.navKey : ""
    onNavKeyChanged: Qt.callLater(navRecord)        // one entry for one click, not for every step in between
    onMainScreenChanged: { navPast = []; navAhead = []; navHere = "" }
    function navRecord() {
        if (navKey === "" || navKey === navHere) return
        if (navHere !== "") { navPast = navPast.concat([navHere]).slice(-50); navAhead = [] }
        navHere = navKey
    }
    function navGo(dir) {
        navRecord()
        var from = (dir < 0 ? navPast : navAhead).slice()
        if (!from.length || !mainScreen) return
        var key = from.pop(), to = (dir < 0 ? navAhead : navPast).concat([navHere])
        if (dir < 0) { navPast = from; navAhead = to } else { navAhead = from; navPast = to }
        navHere = key
        mainScreen.navRestore(key)
        navHere = mainScreen.navKey     // a chat removed meanwhile cannot be opened: stay where we landed
    }

    // every command of menus, toolbar, palette and shortcuts goes through here
    QtObject {
        id: act
        readonly property bool canRevert: !!win.mainScreen && win.mainScreen.editor.canRevert
        readonly property bool canBack: win.navPast.length > 0
        readonly property bool canForward: win.navAhead.length > 0
        function back() { win.navGo(-1) }
        function forward() { win.navGo(1) }
        // «Готово» in the schedule: the calendar opens, a letter flies from the button to every day with a planned post
        function scheduleDone(button) {
            var from = button.mapToItem(sky, button.width / 2, button.height / 2)
            var p = backend.plannedPosts()
            win.mainScreen.goto("calendar")
            win.mainScreen.bigCalendar.show(p.days, p.runs)
            sky.plan(from, p.days)
        }
        function addChannels() { addDlg.open() }
        function checkChats() { checkDlg.start() }
        function sendNow(runId, channel) {
            confirm.ask(Theme.tr("send_now_confirm", [channel]), backend.s.send_now, function () { backend.sendNow(runId) })
        }
        function revertGeneral() {
            confirm.ask(backend.s.apply_general_confirm, backend.s.revert_general, function () { backend.applyGeneral() })
        }
        function applyAll() {
            var info = backend.ownInfo()
            if (info.count === 0) confirm.ask(backend.s.apply_all_none, "", null, { info: true })
            else confirm.ask(Theme.tr("apply_all_confirm", [info.count, info.names]), backend.s.apply_all,
                             function (t, a) { backend.applyAll(t, a) }, { checks: true })
        }
        function removeChannel(cid, title) {
            confirm.ask(Theme.tr("ch_remove_confirm", [title]), backend.s.ch_remove, function () { backend.removeChannel(cid) }, { danger: true })
        }
        // a one-off post at a time of its own; with a run id: change the one that waits
        function addPost(cid, runId) {
            if (!postDlg.ask(cid, runId)) toast.show(backend.s.post_no_chats, "info")
        }
        function reroll() { win.mainScreen.reroll() }
        function removeVariant(i) {
            confirm.ask(Theme.tr("variant_remove_confirm", [i + 1]), backend.s.variant_remove,
                        function () { backend.removeVariant(i) }, { danger: true })
        }
        function exportSettings() { exportDlg.open() }
        function warn(text) { confirm.ask(text, "", null, { info: true, danger: true }) }
        function importSettings() { importDlg.open() }
        function exportJournal() { csvDlg.open() }
        function templates(save) {
            // the dialog works on the variant open in the editor: show the editor first
            if (win.mainScreen.centerKind !== "editor") backend.activateTab("general")
            win.mainScreen.showAnnouncement()
            Qt.callLater(function () { tplDlg.show(save) })
        }
        function showNotices() {
            if (win.shown !== "main" || win.shattering) return
            if (backend.accountAlert.show && !alertDlg.opened) alertDlg.open()
            else if (backend.notices.length > 0 && !noticeDlg.opened && !alertDlg.opened) noticeDlg.open()
        }
        function format(k) { win.mainScreen.format(k) }
        function logout() {
            confirm.ask(backend.s.logout_confirm, backend.s.logout, function () { backend.logout() }, { danger: true })
        }
        function toTray() { win.hide(); if (!win.trayHintShown) { win.trayHintShown = true; backend.trayMessage(backend.s.tray_running) } }
        function palette() { palette.open() }
        function howItWorks() {
            confirm.ask(backend.s.tray_hint_i + "\n\n" + Theme.tr("same_for_all_i", [backend.settings.gapMin, backend.settings.gapMax]),
                        "", null, { info: true })
        }
        function about() { confirm.ask(Theme.tr("about_text", [Qt.application.version || "1.0"]), "", null, { info: true }) }
    }

    Connections {
        target: backend
        function onScreenChanged() { if (!win.shattering) { win.shown = backend.screen; Qt.callLater(act.showNotices) } }
        function onLoginDone(animated) {
            if (animated && Theme.fx) {
                win.shattering = true
                loginHost.skipAnim = true
                mainHost.skipAnim = true
                win.shown = "login"
                mainHost.forceVisible = true
                Qt.callLater(function () { shatter.run(login.card, win.mainScreen) })
            } else win.shown = backend.screen
        }
        function onToast(text, kind) { toast.show(text, kind) }
        function onPostSent() { if (win.visible && win.visibility !== Window.Minimized && win.shown === "main") sky.send() }
        function onOpenPage(page) { win.mainScreen.goto(page) }
        function onOpenSettings(section) { win.mainScreen.goto("settings"); win.mainScreen.settingsPage.section = section }
        function onNoticesChanged() { Qt.callLater(act.showNotices) }
        function onAccountAlertChanged() { Qt.callLater(act.showNotices) }
    }
    Component.onCompleted: { shown = backend.screen; splash.start() }

    onClosing: (close) => {
        if (appEnv.trayAvailable) {
            close.accepted = false
            act.toTray()
        } else backend.quit()
    }

    // everything is drawn at Theme.zoom (Ctrl+wheel): the layout gets the window size divided by the zoom
    Item {
        id: zoomRoot
        width: win.width / Theme.zoom; height: win.height / Theme.zoom
        scale: Theme.zoom; transformOrigin: Item.TopLeft
    Item {
        id: screens
        anchors.fill: parent
        ScreenHost {
            id: mainHost
            anchors.fill: parent
            active: win.shown === "main"
            Loader {
                id: shellLoader
                anchors.fill: parent
                readonly property string variant: backend.settings.uiVariant || "pult"
                readonly property string file: ({ pult: "PultScreen", planner: "PlannerScreen", messenger: "MessengerScreen",
                                                  classic: "ClassicScreen" })[variant] || "PultScreen"
                // the layout is picked in «Настройки»: the new one opens there too, at the same place
                onFileChanged: {
                    var inSettings = backend.activeTab === "settings", section = inSettings && item ? item.settingsPage.section : 0
                    setSource(file + ".qml", { act: act })
                    if (inSettings && item) { item.goto("settings"); item.settingsPage.section = section }
                }
                Component.onCompleted: setSource(file + ".qml", { act: act })
            }
        }
        ScreenHost {
            id: loginHost
            anchors.fill: parent
            active: win.shown === "login"
            z: 2
            Rectangle { anchors.fill: parent; color: Theme.bg }
            LoginScreen { id: login; anchors.fill: parent
                          onForgetRequested: confirm.ask(backend.s.sess_forgot_confirm, backend.s.sess_forgot_btn,
                                                         function () { backend.forgetSession() }, { danger: true }) }
        }
    }

    Shortcut { sequences: [StandardKey.ZoomIn, "Ctrl+=", "Ctrl+Shift+="]; onActivated: backend.zoomStep(1) }
    Shortcut { sequences: [StandardKey.ZoomOut, "Ctrl+-"]; onActivated: backend.zoomStep(-1) }
    Shortcut { sequence: "Ctrl+0"; onActivated: backend.zoomReset() }
    Shortcut { sequences: ["Alt+Left", "Back"]; enabled: win.shown === "main"; onActivated: act.back() }
    Shortcut { sequences: ["Alt+Right", "Forward"]; enabled: win.shown === "main"; onActivated: act.forward() }
    // the «back / forward» buttons of a mouse
    MouseArea {
        anchors.fill: parent; z: 100; enabled: win.shown === "main"
        acceptedButtons: Qt.BackButton | Qt.ForwardButton
        onClicked: (m) => m.button === Qt.BackButton ? act.back() : act.forward()
    }
    Shortcut { sequence: "Ctrl+K"; enabled: win.shown === "main"; onActivated: palette.open() }
    Shortcut { sequence: "Ctrl+Q"; onActivated: backend.quit() }
    Shortcut { sequence: "Ctrl+B"; enabled: win.shown === "main"; onActivated: act.format("bold") }
    Shortcut { sequence: "Ctrl+I"; enabled: win.shown === "main"; onActivated: act.format("italic") }

    AddChannelsDialog { id: addDlg }
    NoticeDialog { id: noticeDlg }
    AccountAlertDialog { id: alertDlg; onClosed: Qt.callLater(act.showNotices) }
    CheckChatsDialog { id: checkDlg }
    FileDialog {
        id: exportDlg
        fileMode: FileDialog.SaveFile
        nameFilters: ["Rassylka (*.rassylka)"]
        defaultSuffix: "rassylka"
        currentFile: "file:///rassylka-" + new Date().toISOString().slice(0, 10) + ".rassylka"
        onAccepted: backend.exportSettings(selectedFile)
    }
    FileDialog {
        id: csvDlg
        fileMode: FileDialog.SaveFile
        nameFilters: ["CSV (*.csv)"]
        defaultSuffix: "csv"
        currentFile: "file:///rassylka-journal-" + new Date().toISOString().slice(0, 10) + ".csv"
        onAccepted: backend.exportJournal(selectedFile)
    }
    FileDialog {
        id: importDlg
        fileMode: FileDialog.OpenFile
        nameFilters: ["Rassylka (*.rassylka)"]
        onAccepted: confirm.ask(backend.s.import_confirm, backend.s.import_btn,
                                function () { backend.importSettings(importDlg.selectedFile) })
    }
    ConfirmDialog { id: confirm }
    TemplatesDialog { id: tplDlg }
    AddPostDialog { id: postDlg }
    CommandPalette {
        id: palette
        commands: [
            { title: backend.s.add_channels, run: act.addChannels },
            { title: backend.s.test_saved, run: function () { backend.sendTest() }, enabled: !backend.editor.tooLong && !backend.editor.previewEmpty },
            { title: backend.s.post_add_menu, run: function () { act.addPost(backend.selectedChannel) } },
            { title: backend.s.reroll_time, run: act.reroll },
            { title: backend.s.check_chats, run: act.checkChats },
            { title: backend.s.tpl_title, run: function () { act.templates(false) } },
            { title: backend.s.tpl_save_cmd, run: function () { act.templates(true) } },
            { title: backend.s.menu_export_csv, run: act.exportJournal },
            { title: backend.s.apply_all_channels, run: act.applyAll, enabled: backend.mode === "detailed" },
            { title: backend.s.revert_general, run: act.revertGeneral, enabled: act.canRevert },
            { title: backend.botEnabled ? backend.s.bot_disable : backend.s.bot_enable, run: function () { backend.toggleBot() } },
            { title: backend.s.big_calendar_title, run: function () { backend.activateTab("calendar") } },
            { title: backend.s.menu_stats, run: function () { backend.activateTab("stats") } },
            { title: backend.s.settings, run: function () { backend.activateTab("settings") } },
            { title: backend.s.account, run: function () { backend.activateTab("account") } },
            { title: backend.s.help_how, run: act.howItWorks },
            { title: backend.s.menu_tray, run: act.toTray, enabled: appEnv.trayAvailable },
            { title: backend.s.menu_logout, run: act.logout }
        ]
    }

    Drift { anchors.fill: parent; z: 10; on: win.active && win.shown === "main" && win.splashDone }
    EnvelopeSky {
        id: sky
        anchors.fill: parent; z: 55
        account: win.mainScreen ? win.mainScreen.menuBar.account : null
        cellAt: function (iso) { return win.mainScreen.bigCalendar.cellOf(iso) }
        onLanded: (iso) => win.mainScreen.bigCalendar.arrived(iso)
    }
    Shatter {
        id: shatter
        anchors.fill: parent
        z: 50
        onFinished: { win.shown = "main"; mainHost.forceVisible = false; win.shattering = false; Qt.callLater(act.showNotices)
                     Qt.callLater(function () { loginHost.skipAnim = false; mainHost.skipAnim = false }) }
    }
    Toast { id: toast; anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 40; z: 60 }
    Splash { id: splash; anchors.fill: parent; z: 100; visible: !win.splashDone; onFinished: win.splashDone = true }
    }
}
