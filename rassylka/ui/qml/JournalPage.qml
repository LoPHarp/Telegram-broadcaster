import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// The whole journal as a table (Pult, Planner list): upcoming posts can be edited right in the row — time typed or ±5 min,
// the day with ‹ ›, two rows dragged onto each other trade places; finished ones link to Telegram.
Item {
    id: root
    property int tab: 0      // 0 upcoming, 1 history, 2 problems
    signal sendNowRequested(int runId, string channel)
    signal addPostRequested(int runId)      // 0 = a new one-off post
    signal spreadRequested()
    signal calendarRequested()
    signal exportRequested()
    onTabChanged: { backend.holdOrder(false); if (tab > 0) backend.markErrorsSeen() }
    // the first column holds the day and time buttons: they need their room in a narrow window too
    readonly property real when: Math.max(0.27, Math.min(0.4, 305 / Math.max(1, width)))
    readonly property var cols: [when, 0.2, 0.16, 0.64 - when]

    // rows keep their places while the pointer is over the list (or a time is being typed)
    property bool typing: false
    function hold() { backend.holdOrder(true); release.restart() }
    Timer { id: release; interval: 600
            onTriggered: if (!root.typing && !(root.visible && upHover.hovered)) backend.holdOrder(false) }
    onTypingChanged: if (!typing) release.restart()
    onVisibleChanged: if (!visible) { typing = false; backend.holdOrder(false) }

    component TabBtn: Item {
        id: tb
        property int idx: 0
        property string label: ""
        property string count: ""
        property bool badge: false
        implicitWidth: tr.implicitWidth + 24; implicitHeight: 34
        readonly property bool cur: root.tab === idx
        Row { id: tr; anchors.centerIn: parent; spacing: 6
            Text { text: tb.label; color: tb.cur ? Theme.text : Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                   font.weight: tb.cur ? Font.DemiBold : Font.Normal; anchors.verticalCenter: parent.verticalCenter }
            Rectangle { visible: tb.count !== ""; implicitWidth: bc.implicitWidth + 10; implicitHeight: 16; radius: 8
                        color: tb.badge ? Theme.errorBadgeBg : Theme.panelHeader; anchors.verticalCenter: parent.verticalCenter
                        Text { id: bc; anchors.centerIn: parent; text: tb.count; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                               color: tb.badge ? Theme.errorBadgeText : Theme.text2 } } }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; color: Theme.accent; visible: tb.cur }
        HoverGlow { radius: 4 }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.tab = tb.idx }
    }

    // one table row; `editable` rows (upcoming) have the editing controls
    component Row1: Item {
        id: rw
        property var d: ({})
        property bool editable: false
        property real w: 100
        signal sendNow()
        width: w; height: Math.round(50 * Theme.grow)
        z: dh.active ? 5 : 0     // the dragged row passes over the others
        readonly property bool canAct: d.status === "planned" || d.status === "rescheduled"
        // the row just changed by the user lights up, so the eye can follow it
        readonly property string stamp: (d.dayIso || "") + " " + (d.time || "")
        property int stampId: -1
        onStampChanged: { if (stampId === d.id) glow.restart(); stampId = d.id }
        readonly property color stColor: d.status === "planned" ? Theme.info : d.status === "rescheduled" ? Theme.warn
                                         : d.status === "error" ? Theme.error : d.status === "sent" ? Theme.ok : Theme.sent
        Rectangle { id: card; width: rw.width; height: rw.height
            color: dropA.containsDrag ? Theme.accentSoft : (hov.hovered ? Theme.rowHover : Theme.panel)
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.lineInner }
            Rectangle { id: lit; anchors.fill: parent; color: Theme.info; opacity: 0
                        SequentialAnimation { id: glow
                            NumberAnimation { target: lit; property: "opacity"; to: 0.28; duration: Theme.d(150) }
                            PauseAnimation { duration: Theme.d(300) }
                            NumberAnimation { target: lit; property: "opacity"; to: 0; duration: Theme.d(700) } } }
            property int runId: rw.d.id
            Drag.active: dh.active; Drag.source: card; Drag.hotSpot.x: width / 2; Drag.hotSpot.y: height / 2
            states: State { when: dh.active; PropertyChanges { target: card; z: 20; opacity: 0.85 } }
            Behavior on y { enabled: !dh.active; NumberAnimation { duration: Theme.d(150) } }
            HoverHandler { id: hov }
            DragHandler { id: dh; enabled: rw.editable && rw.canAct; target: card; xAxis.enabled: false; cursorShape: Qt.ClosedHandCursor
                          onActiveChanged: if (!active) { card.Drag.drop(); card.x = 0; card.y = 0 } }
            Row {
                anchors.fill: parent; anchors.leftMargin: 12
                // when
                Item { width: rw.w * root.cols[0] - 12; height: rw.height
                    Row { visible: rw.editable && rw.canAct; anchors.verticalCenter: parent.verticalCenter; spacing: 6
                        Icon { name: "menu"; size: 12; color: Theme.text3; anchors.verticalCenter: parent.verticalCenter; opacity: hov.hovered ? 1 : 0.4
                               rotation: 90 }
                        IconBtn { icon: "left"; size: 22; iconSize: 11; framed: true; tip: backend.s.jr_day_prev; anchors.verticalCenter: parent.verticalCenter
                                  onClicked: { root.hold(); backend.stepRunDay(rw.d.id, -1) } }
                        Text { text: rw.d.dayText || ""; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; width: 70; horizontalAlignment: Text.AlignHCenter
                               anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight }
                        IconBtn { icon: "right"; size: 22; iconSize: 11; framed: true; tip: backend.s.jr_day_next; anchors.verticalCenter: parent.verticalCenter
                                  onClicked: { root.hold(); backend.stepRunDay(rw.d.id, 1) } }
                        Item { width: 4; height: 1 }
                        IconBtn { icon: "minus"; size: 22; iconSize: 10; framed: true; tip: backend.s.jr_min5; anchors.verticalCenter: parent.verticalCenter
                                  onClicked: { root.hold(); backend.shiftRun(rw.d.id, -5) } }
                        Field { id: tf; width: 56; implicitHeight: 24; center: true; monoFont: true; text: rw.d.time || ""; maximumLength: 5
                                anchors.verticalCenter: parent.verticalCenter; ToolTip.visible: hovered; ToolTip.text: backend.s.jr_time_tip
                                onAccepted: { root.hold(); backend.setRunTime(rw.d.id, text); focus = false }
                                onActiveFocusChanged: { root.typing = activeFocus
                                    if (activeFocus) root.hold(); else text = Qt.binding(function () { return rw.d.time || "" }) } }
                        IconBtn { icon: "plus"; size: 22; iconSize: 10; framed: true; tip: backend.s.jr_plus5; anchors.verticalCenter: parent.verticalCenter
                                  onClicked: { root.hold(); backend.shiftRun(rw.d.id, 5) } }
                    }
                    Column { visible: !(rw.editable && rw.canAct); anchors.verticalCenter: parent.verticalCenter
                        Text { text: rw.d.when || ""; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.mono }
                    }
                }
                Item { width: rw.w * root.cols[1]; height: rw.height
                    Row { anchors.verticalCenter: parent.verticalCenter; spacing: 8; width: parent.width - 8
                        Avatar { size: 24; source: rw.d.avatar || ""; initials: rw.d.initials || "?"; color: rw.d.color || "#4A5568" }
                        Text { text: rw.d.channel || ""; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; elide: Text.ElideRight
                               width: parent.width - 32; anchors.verticalCenter: parent.verticalCenter } } }
                Item { width: rw.w * root.cols[2]; height: rw.height
                    Row { anchors.verticalCenter: parent.verticalCenter; spacing: 6
                        Rectangle { width: 8; height: 8; radius: 2; color: rw.stColor; anchors.verticalCenter: parent.verticalCenter }
                        Text { text: rw.d.statusText || ""; color: rw.d.status === "error" ? Theme.errorText : Theme.text; font.pixelSize: Theme.fs
                               font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter } } }
                Item { width: rw.w * root.cols[3] - 12; height: rw.height
                    Row { anchors.fill: parent; spacing: 6
                        Column { width: parent.width - actions.width - 6; anchors.verticalCenter: parent.verticalCenter; spacing: 1
                            Text { width: parent.width; elide: Text.ElideRight
                                   text: rw.d.details || ""; color: rw.d.status === "error" ? Theme.errorText : Theme.text2
                                   font.pixelSize: Theme.fsSmall; font.family: Theme.font
                                   MouseArea { id: dm; anchors.fill: parent; hoverEnabled: true }
                                   ToolTip.visible: dm.containsMouse && text.length > 50; ToolTip.text: text; ToolTip.delay: 400 }
                            // which days the schedule allows: why ‹ › may jump over a week
                            Text { visible: rw.editable && !!rw.d.rule; width: parent.width; elide: Text.ElideRight
                                   text: rw.d.rule || ""; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
                        Row { id: actions; spacing: 4; anchors.verticalCenter: parent.verticalCenter
                            IconBtn { visible: rw.editable && rw.canAct && rw.d.oneOff === true; icon: "pencil"; size: 24; iconSize: 12; framed: true
                                      tip: backend.s.post_edit; onClicked: root.addPostRequested(rw.d.id) }
                            IconBtn { visible: rw.editable && rw.canAct && rw.d.oneOff !== true; enabled: rw.d.canDice === true; icon: "dice"; size: 24; iconSize: 13; framed: true
                                      tip: backend.s.dice_one; onClicked: { root.hold(); backend.rerollRun(rw.d.id) } }
                            IconBtn { visible: rw.canAct; icon: "play"; size: 24; iconSize: 12; framed: true; tip: backend.s.send_now; onClicked: rw.sendNow() }
                            IconBtn { visible: rw.canAct; icon: "skip"; size: 24; iconSize: 12; framed: true; tip: backend.s.ov_skip
                                      onClicked: backend.skipRun(rw.d.id) }
                            IconBtn { visible: !!rw.d.link; icon: "link"; size: 24; iconSize: 12; framed: true; tip: backend.s.open_in_tg
                                      onClicked: backend.openLink(rw.d.link) }
                        }
                    }
                }
            }
        }
        DropArea { id: dropA; anchors.fill: parent; enabled: rw.editable && rw.canAct
                   onDropped: (drop) => { if (drop.source && drop.source.runId !== undefined && drop.source.runId !== rw.d.id)
                                              Qt.callLater(backend.swapRuns, drop.source.runId, rw.d.id) } }
    }

    ColumnLayout {
        anchors.fill: parent; spacing: 8
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            TabBtn { idx: 0; label: backend.s.upcoming; count: String(backend.upcomingModel.count) }
            TabBtn { idx: 1; label: backend.s.history }
            TabBtn { idx: 2; label: backend.s.problems; count: backend.problemModel.count > 0 ? String(backend.problemModel.count) : ""; badge: true }
            Item { Layout.fillWidth: true }
            Text { text: backend.s.col_channel; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font; Layout.leftMargin: 8 }
            ComboX { id: chFilter; textRole: "title"; model: backend.journalChannels; currentIndex: backend.journalChannelIndex; implicitWidth: 170
                     onActivated: (i) => backend.setJournalChannel(backend.journalChannels[i].id) }
            ComboX { textRole: "title"; model: backend.journalStatuses; currentIndex: backend.journalStatusIndex; implicitWidth: 150
                     onActivated: (i) => backend.setJournalStatus(backend.journalStatuses[i].id) }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            Text { visible: root.tab === 0; text: backend.holdingOrder ? backend.s.jr_wait_sort : backend.s.jr_hint; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                   Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Item { visible: root.tab !== 0; Layout.fillWidth: true }
            Btn { visible: root.tab === 0; icon: "plus"; text: backend.s.post_add; implicitHeight: 28; onClicked: root.addPostRequested(0) }
            Btn { visible: root.tab === 0; icon: "dice"; text: backend.s.spread_btn; tip: backend.s.spread_btn_tip; implicitHeight: 28
                  onClicked: root.spreadRequested() }
            Btn { visible: root.tab === 0; icon: "calendar"; text: backend.s.jr_open_cal; implicitHeight: 28; onClicked: root.calendarRequested() }
            Btn { icon: "download"; text: backend.s.menu_export_csv; implicitHeight: 28; onClicked: root.exportRequested() }
        }
        Card {
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true
            Rectangle { id: thead; x: 1; y: 1; width: parent.width - 2; height: Theme.rowH + 6; color: Theme.panelHeader; radius: 9
                Rectangle { width: parent.width; height: 10; anchors.bottom: parent.bottom; color: parent.color }
                Row { anchors.fill: parent; anchors.leftMargin: 12
                    Repeater { model: [backend.s.col_when, backend.s.col_channel, backend.s.col_status, backend.s.col_details]
                        Text { width: (thead.width) * root.cols[index] - (index === 0 || index === 3 ? 12 : 0); height: thead.height; verticalAlignment: Text.AlignVCenter
                               text: modelData; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.weight: Font.DemiBold; font.family: Theme.font } } } }
            StackLayout {
                anchors.top: thead.bottom; anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                anchors.margins: 1
                currentIndex: root.tab
                ListView {
                    id: upList; clip: true; model: backend.upcomingModel; boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { width: 6 }
                    move: Transition { NumberAnimation { property: "y"; duration: Theme.d(450); easing.type: Easing.InOutCubic } }
                    displaced: Transition { NumberAnimation { property: "y"; duration: Theme.d(450); easing.type: Easing.InOutCubic } }
                    add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(300) } }
                    HoverHandler { id: upHover; onHoveredChanged: if (!hovered) release.restart() }
                    delegate: Row1 { w: upList.width; d: model; editable: true; onSendNow: root.sendNowRequested(model.id, model.channel) }
                    footer: Column { width: upList.width
                        Text { visible: upList.count === 0; text: backend.s.journal_empty_up; color: Theme.text2; height: 40; leftPadding: 12
                               verticalAlignment: Text.AlignVCenter; font.pixelSize: Theme.fs; font.family: Theme.font } }
                }
                ListView {
                    id: histList; clip: true; model: backend.historyModel; boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { width: 6 }
                    delegate: Row1 { w: histList.width; d: model }
                    footer: Text { visible: histList.count === 0; text: backend.s.journal_empty_hist; color: Theme.text2; height: 40; leftPadding: 12
                                   verticalAlignment: Text.AlignVCenter; font.pixelSize: Theme.fs; font.family: Theme.font }
                }
                ListView {
                    id: probList; clip: true; model: backend.problemModel; boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { width: 6 }
                    delegate: Row1 { w: probList.width; d: model }
                    footer: Text { visible: probList.count === 0; text: backend.s.journal_empty_problems; color: Theme.text2; height: 40; leftPadding: 12
                                   verticalAlignment: Text.AlignVCenter; font.pixelSize: Theme.fs; font.family: Theme.font }
                }
            }
        }
    }
}
