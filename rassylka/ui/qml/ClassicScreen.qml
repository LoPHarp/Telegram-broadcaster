import QtQuick
import QtQuick.Effects
import QtQuick.Layouts

// «Классический» layout: IDE-like main window (docs/REDESIGN_UI.md §2): menu, toolbar, activity bar, Channels | centre | Properties, status bar.
Item {
    id: root
    property var act
    property alias menuBar: menuBar
    property alias bigCalendar: bigCal
    readonly property var lay: backend.layout
    readonly property string centerKind: {
        var t = backend.tabs
        for (var i = 0; i < t.length; ++i) if (t[i].key === backend.activeTab) return t[i].kind
        return "editor"
    }
    property alias journal: journal
    property alias editor: editorArea
    property alias settingsPage: settingsPage

    // panel sizes: live while dragging, saved on release
    property real chW: lay.channelsW
    property real prW: lay.propsW
    property real jH: lay.journalH
    property real pvW: lay.previewW
    // side panels give way so the centre keeps at least ~640 px (narrow windows, large zoom)
    readonly property real chWe: Math.max(190, Math.min(chW, width - 40 - 24 - 760))
    // editor tabs go in two steps: 0 «Объявление» (variants, pictures, text | preview), 1 «Расписание»
    property int step: 0
    // another tab (general text ↔ a chat) always opens on its announcement
    readonly property string tabKey: backend.activeTab
    onTabKeyChanged: step = 0
    Connections {
        target: backend
        function onLayoutChanged() { root.chW = root.lay.channelsW; root.prW = root.lay.propsW; root.jH = root.lay.journalH; root.pvW = root.lay.previewW }
    }

    function reroll() {
        if (props.visible && props.diceReady) props.rollDice()
        else backend.reroll()
    }
    component StepPill: Rectangle {
        id: sp
        property int n: 0
        property string label: ""
        readonly property bool cur: root.step === n
        implicitWidth: spr.implicitWidth + 22; implicitHeight: 28
        radius: 14
        color: cur ? Theme.accentSoft : (spm.containsMouse ? Theme.hover : "transparent")
        border.color: cur ? Theme.accent : Theme.border
        Row {
            id: spr; anchors.centerIn: parent; spacing: 7
            Rectangle { width: 18; height: 18; radius: 9; color: sp.cur ? Theme.accent : Theme.bg; border.color: Theme.borderStrong
                        anchors.verticalCenter: parent.verticalCenter
                        Text { anchors.centerIn: parent; text: sp.n + 1; color: sp.cur ? Theme.accentText : Theme.text; font.pixelSize: Theme.fsSmall; font.bold: true
                               font.family: Theme.font } }
            Text { text: sp.label; color: sp.cur ? Theme.text : Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                   font.weight: sp.cur ? Font.DemiBold : Font.Normal; anchors.verticalCenter: parent.verticalCenter }
        }
        MouseArea { id: spm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.step = sp.n }
    }
    readonly property string navKey: centerKind === "editor" ? "editor|" + step + "|" + backend.activeTab : centerKind + "||"
    function navRestore(key) {
        var a = key.split("|")
        if (a[0] !== "editor") { backend.activateTab(a[0]); return }
        var tools = ["calendar", "stats", "settings", "account"]
        for (var i = 0; i < tools.length; ++i) backend.closeTab(tools[i])
        backend.activateTab(a[2]); root.step = parseInt(a[1])
    }
    function format(k) { if (root.centerKind === "editor") editorArea.format(k) }
    function showAnnouncement() { root.step = 0 }
    function goto(page) { if (page === "schedule") root.step = 1; else if (page === "ads") root.step = 0
                          else if (["calendar", "stats", "settings", "account"].indexOf(page) >= 0) backend.activateTab(page) }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        MenuBarX { id: menuBar; Layout.fillWidth: true; act: root.act }
        ToolBarX { Layout.fillWidth: true; act: root.act }

        // body: desaturates when posting is switched off
        Item {
            id: body
            Layout.fillWidth: true; Layout.fillHeight: true
            property real sat: backend.botEnabled ? 0 : -0.85
            Behavior on sat { NumberAnimation { duration: Theme.d(400); easing.type: Easing.InOutQuad } }
            layer.enabled: Theme.shaders && sat < -0.01
            layer.effect: MultiEffect { saturation: body.sat; brightness: body.sat * 0.05 }

            Rectangle { anchors.fill: parent; color: Theme.gap }
            RowLayout {
                anchors.fill: parent
                anchors.topMargin: 6; anchors.bottomMargin: 6; anchors.rightMargin: 6
                spacing: 6
                ActivityBar { Layout.fillHeight: true; onJournalToggled: backend.setLayout("journalOn", !backend.layout.journalOn) }
                Island {
                    visible: root.lay.channelsOn
                    Layout.fillHeight: true; Layout.preferredWidth: root.chWe
                    ChannelsPanel {
                        anchors.fill: parent
                        onAddClicked: root.act.addChannels()
                        onRemoveRequested: (cid, t) => root.act.removeChannel(cid, t)
                    }
                    Splitter { anchors.right: parent.right; anchors.rightMargin: -6; width: 6; height: parent.height
                               onMoved: (d) => root.chW = Math.max(190, Math.min(420, root.chW + d))
                               onReleased: backend.setLayout("channelsW", Math.round(root.chW)) }
                }
                // centre
                ColumnLayout {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    spacing: 6
                    // tabs + steps
                    Island {
                        Layout.fillWidth: true; Layout.preferredHeight: root.centerKind === "editor" ? 30 + 44 : 30
                        ColumnLayout {
                            anchors.fill: parent; spacing: 0
                            EditorTabs { Layout.fillWidth: true }
                            Rectangle {
                                id: isEditorTop
                                visible: root.centerKind === "editor"
                                Layout.fillWidth: true; Layout.preferredHeight: 44
                                color: Theme.panel
                                Row {
                                    x: 12; anchors.verticalCenter: parent.verticalCenter; spacing: 10
                                    StepPill { n: 0; label: backend.s.step_ad }
                                    Icon { name: "chevronRight"; size: 13; stroke: 2; color: Theme.text3; anchors.verticalCenter: parent.verticalCenter }
                                    StepPill { n: 1; label: backend.s.step_schedule }
                                }
                            }
                        }
                    }
                    Item {
                        id: center
                        Layout.fillWidth: true; Layout.fillHeight: true
                        // step 1: announcement | preview
                        RowLayout {
                            anchors.fill: parent
                            spacing: 6
                            visible: root.centerKind === "editor" && root.step === 0
                            Appear {}
                            Island {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                EditorArea {
                                    id: editorArea
                                    anchors.fill: parent
                                    onRevertRequested: root.act.revertGeneral()
                                    onRemoveVariantRequested: (i) => root.act.removeVariant(i)
                                    onTemplatesRequested: root.act.templates(false)
                                }
                            }
                            Island {
                                Layout.fillHeight: true
                                Layout.preferredWidth: Math.max(260, Math.min(root.pvW, center.width - 420))
                                ColumnLayout {
                                    anchors.fill: parent; spacing: 0
                                    PreviewPane { id: preview; Layout.fillWidth: true; Layout.fillHeight: true }
                                    // next step — at the bottom of the preview, no extra row under the islands
                                    Rectangle {
                                        Layout.fillWidth: true; Layout.preferredHeight: 48
                                        color: Theme.panel
                                        Rectangle { width: parent.width; height: 1; color: Theme.line }
                                        Btn { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
                                              kind: "primary"; implicitHeight: 32; text: backend.s.step_next + "  →"
                                              onClicked: root.step = 1 }
                                    }
                                }
                                Splitter { anchors.left: parent.left; anchors.leftMargin: -6; width: 6; height: parent.height
                                           onMoved: (d) => root.pvW = Math.max(260, Math.min(560, root.pvW - d))
                                           onReleased: backend.setLayout("previewW", Math.round(root.pvW)) }
                            }
                        }
                        // step 2: when and where | calendar
                        RowLayout {
                            anchors.fill: parent
                            spacing: 6
                            visible: root.centerKind === "editor" && root.step === 1
                            Appear {}
                            Island {
                                Layout.fillHeight: true
                                Layout.preferredWidth: Math.max(370, Math.min(root.prW + 60, center.width * 0.42))
                                PropertiesPanel { id: props; anchors.fill: parent; onBackRequested: root.step = 0; onDoneRequested: (b) => root.act.scheduleDone(b) }
                            }
                            Island {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                ColumnLayout {
                                    anchors.fill: parent; spacing: 0
                                    SpreadBar { Layout.fillWidth: true; Layout.margins: visible ? 10 : 0; Layout.bottomMargin: 0 }
                                    PlanCalendar { Layout.fillWidth: true; Layout.fillHeight: true; spreadButton: true }
                                }
                            }
                        }
                        Island {
                            anchors.fill: parent
                            visible: root.centerKind !== "editor"
                            SettingsPage { id: settingsPage; anchors.fill: parent; visible: root.centerKind === "settings"
                                           onExportRequested: root.act.exportSettings(); onImportRequested: root.act.importSettings()
                                           onWarnRequested: (t) => root.act.warn(t)
                                           Appear {} }
                            AccountPage { anchors.fill: parent; visible: root.centerKind === "account"; onLogoutRequested: root.act.logout()
                                          Appear {} }
                            BigCalendarPage { id: bigCal; anchors.fill: parent; visible: root.centerKind === "calendar"; Appear {} }
                            StatsPage { anchors.fill: parent; visible: root.centerKind === "stats"
                                        onOpenChat: (id) => backend.showChannel(id); Appear {} }
                        }
                    }
                    Island {
                        visible: root.lay.journalOn
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.max(110, Math.min(root.jH, root.height - 420))
                        JournalDock { id: journal; anchors.fill: parent; onCloseRequested: backend.setLayout("journalOn", false)
                                      onSendNowRequested: (id, ch) => root.act.sendNow(id, ch)
                                      onAddPostRequested: (id) => root.act.addPost(backend.selectedChannel, id)
                                      onEditQueueRequested: queueDlg.open() }
                        Splitter { vertical: true; anchors.top: parent.top; anchors.topMargin: -6; height: 6; width: parent.width
                                   onMoved: (d) => root.jH = Math.max(110, Math.min(root.height - 420, root.jH - d))
                                   onReleased: backend.setLayout("journalH", Math.round(root.jH)) }
                    }
                }
            }
            // software renderer: no desaturation shader → a grey veil instead
            Rectangle { anchors.fill: parent; visible: !Theme.shaders; color: Theme.bg; opacity: -body.sat * 0.55 }
        }
        StatusBarX {
            Layout.fillWidth: true
            onErrorsClicked: { if (!backend.layout.journalOn) backend.setLayout("journalOn", true); journal.tab = 2 }
            onSettingsClicked: (sec) => { backend.activateTab("settings"); settingsPage.section = sec }
        }
    }

    // moving, swapping, skipping and «раскидать»: the same table the other layouts have
    ModalPopup {
        id: queueDlg
        width: Math.min(1180, (parent ? parent.width / Theme.zoom : 1280) - 60)
        height: Math.min(720, (parent ? parent.height / Theme.zoom : 760) - 60)
        contentItem: ColumnLayout {
            spacing: 0
            RowLayout {
                Layout.fillWidth: true; Layout.preferredHeight: 38; Layout.leftMargin: 14; Layout.rightMargin: 8
                Text { text: backend.s.queue_edit; color: Theme.text; font.pixelSize: Theme.fsText; font.weight: Font.DemiBold; font.family: Theme.font }
                Item { Layout.fillWidth: true }
                IconBtn { icon: "close"; iconSize: 12; tip: backend.s.close; onClicked: queueDlg.close() }
            }
            SpreadBar { Layout.fillWidth: true; Layout.leftMargin: 12; Layout.rightMargin: 12; Layout.bottomMargin: 6 }
            // this window has no calendar to draw the proposal on, so it is listed: chat, where from, where to
            Flickable {
                visible: backend.spread.active === true
                Layout.fillWidth: true; Layout.leftMargin: 14; Layout.rightMargin: 14; Layout.bottomMargin: 6
                Layout.preferredHeight: Math.min(moves.implicitHeight, 120); contentHeight: moves.implicitHeight; clip: true
                Column {
                    id: moves
                    spacing: 3
                    Repeater {
                        model: backend.spread.items || []
                        Text { text: modelData.channel + ":  " + modelData.fromText + "  →  " + modelData.toText
                               color: Theme.text; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                    }
                }
            }
            JournalPage {
                Layout.fillWidth: true; Layout.fillHeight: true; Layout.margins: 12; Layout.topMargin: 0
                onSendNowRequested: (id, ch) => root.act.sendNow(id, ch)
                onAddPostRequested: (id) => root.act.addPost(backend.selectedChannel, id)
                onSpreadRequested: backend.startSpread()
                onCalendarRequested: { queueDlg.close(); backend.activateTab("calendar") }
                onExportRequested: root.act.exportJournal()
            }
        }
    }
}
