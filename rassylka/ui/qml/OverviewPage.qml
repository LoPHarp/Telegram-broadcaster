import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Обзор»: what goes out next, the last 30 days, the queue and what needs attention (the Pult layout).
Flickable {
    id: root
    signal action(string key)        // add-chats | spread | calendar | templates | journal | journal-problems | schedule | bot-on | chat:<id>
    signal sendNow(int runId, string channel)
    readonly property var ov: backend.overview
    readonly property var nx: ov.next || ({})
    // times are edited in place: nothing jumps away while the pointer is still there
    property int typing: 0
    function hold() { backend.holdOrder(true); release.restart() }
    Timer { id: release; interval: 600
            onTriggered: if (root.typing <= 0 && !(root.visible && (nextHover.hovered || queueHover.hovered))) backend.holdOrder(false) }
    onTypingChanged: if (typing <= 0) release.restart()
    onVisibleChanged: if (!visible) { typing = 0; backend.holdOrder(false) }
    contentHeight: col.implicitHeight + 8
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar { width: 6 }

    ColumnLayout {
        id: col
        width: root.width - 6
        spacing: 12

        GridLayout {
            Layout.fillWidth: true
            columns: root.width > 980 ? 3 : 1
            columnSpacing: 12; rowSpacing: 12

            // ── next publication
            Card {
                Layout.fillWidth: true; Layout.preferredWidth: 400; Layout.fillHeight: true
                Layout.minimumHeight: 190
                implicitHeight: nextCol.implicitHeight + 36
                HoverHandler { id: nextHover; onHoveredChanged: if (!hovered) release.restart() }
                // another publication (or another time) fades in instead of being swapped at once
                property string stamp: (root.nx.runId || 0) + " " + (root.nx.when || "")
                onStampChanged: swapIn.restart()
                ParallelAnimation { id: swapIn
                    NumberAnimation { target: nextCol; property: "opacity"; from: 0.15; to: 1; duration: Theme.d(450); easing.type: Easing.OutCubic }
                    NumberAnimation { target: slide; property: "y"; from: 10; to: 0; duration: Theme.d(450); easing.type: Easing.OutCubic } }
                ColumnLayout {
                    transform: Translate { id: slide }
                    id: nextCol
                    anchors.fill: parent; anchors.margins: 18
                    spacing: 10
                    RowLayout {
                        spacing: 8
                        Rectangle { width: 8; height: 8; radius: 4; color: root.ov.botOn ? Theme.ok : Theme.text3
                                    SequentialAnimation on opacity { running: Theme.anim && root.ov.botOn; loops: Animation.Infinite
                                        NumberAnimation { to: 0.35; duration: 1000 } NumberAnimation { to: 1; duration: 1000 } } }
                        Cap { text: backend.s.ov_next }
                    }
                    Text {
                        visible: root.ov.hasNext
                        text: root.nx.rel || ""
                        color: Theme.text; font.pixelSize: Math.round(32 * Theme.fontScale); font.weight: Font.Bold; font.family: Theme.font
                    }
                    RowLayout {
                        visible: root.ov.hasNext; spacing: 10
                        Avatar { size: 32; source: root.nx.avatar || ""; initials: root.nx.initials || "?"; color: root.nx.color || "#4A5568" }
                        ColumnLayout {
                            spacing: 0; Layout.fillWidth: true
                            Text { text: root.nx.channel || ""; color: Theme.text; font.pixelSize: Theme.fsText; font.weight: Font.DemiBold
                                   font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true }
                            Text { text: (root.nx.when || "") + " · " + (root.nx.what || ""); color: Theme.text2; font.pixelSize: Theme.fsSmall
                                   font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true }
                        }
                    }
                    Text {
                        visible: !root.ov.hasNext
                        text: backend.s.status_nothing; color: Theme.text2; font.pixelSize: Theme.fsText; font.family: Theme.font
                    }
                    RowLayout {
                        visible: root.ov.hasNext; spacing: 8
                        Text { text: backend.s.ov_time; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
                        TimeField { value: root.nx.time || "00:00"; implicitHeight: 28; implicitWidth: 64
                                    ToolTip.visible: hovered && !activeFocus; ToolTip.text: backend.s.jr_time_tip
                                    onActiveFocusChanged: { root.typing += activeFocus ? 1 : -1; if (activeFocus) root.hold() }
                                    onCommitted: (v) => { root.hold(); backend.setRunTime(root.nx.runId, v) }
                                    onAccepted: focus = false }
                    }
                    Item { Layout.fillHeight: true }
                    Flow {
                        Layout.fillWidth: true; spacing: 8; visible: root.ov.hasNext
                        Btn { kind: "primary"; icon: "play"; implicitHeight: 30; text: backend.s.send_now
                              onClicked: root.sendNow(root.nx.runId, root.nx.channel) }
                        Btn { icon: "dice"; implicitHeight: 30; text: backend.s.reroll_time; enabled: root.nx.canDice === true; tip: backend.s.dice_one
                              onClicked: { root.hold(); backend.rerollRun(root.nx.runId) } }
                        Btn { kind: "ghost"; icon: "skip"; implicitHeight: 30; text: backend.s.ov_skip; onClicked: root.action("skip:" + root.nx.runId) }
                    }
                }
            }
            // ── 30 days
            Card {
                Layout.fillWidth: true; Layout.preferredWidth: 300; Layout.fillHeight: true
                implicitHeight: 190
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 18; spacing: 6
                    Cap { text: backend.s.ov_30days }
                    RowLayout {
                        spacing: 8
                        Text { text: root.ov.sent; color: Theme.text; font.pixelSize: Math.round(30 * Theme.fontScale); font.weight: Font.Bold; font.family: Theme.font }
                        Text { text: Theme.plural("ov_posts_word", root.ov.sent); color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                               Layout.alignment: Qt.AlignBottom; Layout.bottomMargin: 4 }
                    }
                    RowLayout {
                        spacing: 14
                        Text { text: "✓ " + root.ov.okText + " " + backend.s.ov_ok; color: Theme.ok; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                        Text { visible: root.ov.errors > 0; text: "⚠ " + Theme.plural("ov_errors", root.ov.errors); color: Theme.errorText
                               font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                    }
                    Item { Layout.fillHeight: true }
                    // five weeks, the last one ends today
                    Row {
                        Layout.fillWidth: true; Layout.preferredHeight: 62; spacing: 10
                        Repeater {
                            model: root.ov.bars || []
                            Item {
                                width: (parent.width - 40) / 5; height: 62
                                Rectangle { anchors.bottom: lab.top; anchors.bottomMargin: 3; width: parent.width; radius: 3
                                            height: Math.max(2, 44 * modelData.frac)
                                            color: modelData.sent + modelData.errors > 0 ? Theme.chartSent : Theme.chartDim
                                            Rectangle { anchors.top: parent.top; width: parent.width; radius: 3
                                                        height: modelData.errors > 0 ? Math.max(2, 44 * modelData.errFrac) : 0; color: Theme.chartError }
                                            ToolTip.visible: bm.containsMouse; ToolTip.text: modelData.label + ": " + modelData.sent + " / " + modelData.errors
                                            MouseArea { id: bm; anchors.fill: parent; hoverEnabled: true } }
                                Text { id: lab; anchors.bottom: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter; text: modelData.label
                                       color: Theme.text3; font.pixelSize: Theme.fsSmall - 1; font.family: Theme.mono }
                            }
                        }
                    }
                }
            }
            // ── views
            Card {
                Layout.fillWidth: true; Layout.preferredWidth: 300; Layout.fillHeight: true
                implicitHeight: 190
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 18; spacing: 6
                    Cap { text: backend.s.ov_views }
                    RowLayout {
                        spacing: 8
                        Text { text: Number(root.ov.views || 0).toLocaleString(Qt.locale(), "f", 0); color: Theme.text
                               font.pixelSize: Math.round(30 * Theme.fontScale); font.weight: Font.Bold; font.family: Theme.font }
                        Text { text: backend.s.ov_30d; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                               Layout.alignment: Qt.AlignBottom; Layout.bottomMargin: 4 }
                    }
                    Item { Layout.fillHeight: true }
                    Repeater {
                        model: root.ov.topChats || []
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 2
                            RowLayout { Layout.fillWidth: true
                                Text { text: modelData.name; color: Theme.text; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                                       elide: Text.ElideRight; Layout.fillWidth: true }
                                Text { text: modelData.views; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.mono } }
                            Rectangle { Layout.fillWidth: true; height: 5; radius: 2; color: Theme.panelHeader
                                        Rectangle { width: parent.width * modelData.frac; height: 5; radius: 2; color: Theme.info } }
                        }
                    }
                    Text { visible: (root.ov.topChats || []).length === 0; text: backend.s.ov_no_views; color: Theme.text3
                           font.pixelSize: Theme.fsSmall; font.family: Theme.font; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                }
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: root.width > 980 ? 2 : 1
            columnSpacing: 12; rowSpacing: 12
            // ── queue
            Card {
                Layout.fillWidth: true; Layout.preferredWidth: 480; Layout.alignment: Qt.AlignTop
                implicitHeight: qCol.implicitHeight + 28
                ColumnLayout {
                    id: qCol
                    anchors.fill: parent; anchors.margins: 16; spacing: 2
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: backend.s.ov_queue; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold; font.family: Theme.font; Layout.fillWidth: true }
                        Btn { kind: "ghost"; implicitHeight: 24; text: backend.s.ov_all_journal; onClicked: root.action("journal") }
                    }
                    ListView {
                        id: queueList
                        Layout.fillWidth: true; implicitHeight: contentHeight
                        interactive: false
                        model: backend.queueModel
                        HoverHandler { id: queueHover; onHoveredChanged: if (!hovered) release.restart() }
                        move: Transition { NumberAnimation { property: "y"; duration: Theme.d(450); easing.type: Easing.InOutCubic } }
                        displaced: Transition { NumberAnimation { property: "y"; duration: Theme.d(450); easing.type: Easing.InOutCubic } }
                        add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(300) } }
                        section.property: "label"
                        section.delegate: Cap { required property string section; text: section; color: Theme.text3
                                                topPadding: 8; bottomPadding: 2 }
                        delegate: Rectangle {
                            id: qr
                            width: queueList.width; height: Math.round(40 * Theme.grow); color: qh.hovered ? Theme.rowHover : "transparent"
                            property string stamp: model.time
                            property int stampId: -1
                            onStampChanged: { if (stampId === model.runId) glow.restart(); stampId = model.runId }
                            Rectangle { width: parent.width; height: 1; color: Theme.lineInner }
                            Rectangle { id: lit; anchors.fill: parent; color: Theme.info; opacity: 0
                                        SequentialAnimation { id: glow
                                            NumberAnimation { target: lit; property: "opacity"; to: 0.28; duration: Theme.d(150) }
                                            PauseAnimation { duration: Theme.d(300) }
                                            NumberAnimation { target: lit; property: "opacity"; to: 0; duration: Theme.d(700) } } }
                            HoverHandler { id: qh }
                            RowLayout {
                                anchors.fill: parent; anchors.leftMargin: 4; anchors.rightMargin: 4; spacing: 10
                                TimeField { value: model.time; implicitHeight: 26; implicitWidth: 56; color: Theme.info
                                            ToolTip.visible: hovered && !activeFocus; ToolTip.text: backend.s.jr_time_tip
                                            onActiveFocusChanged: { root.typing += activeFocus ? 1 : -1; if (activeFocus) root.hold() }
                                            onCommitted: (v) => { root.hold(); backend.setRunTime(model.runId, v) }
                                            onAccepted: focus = false }
                                Avatar { size: 24; source: model.avatar; initials: model.initials; color: model.color }
                                ColumnLayout { spacing: 0; Layout.fillWidth: true
                                    Text { text: model.channel; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true }
                                    Text { text: model.what; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true } }
                                Text { text: model.rel; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                                IconBtn { icon: "dice"; size: 24; iconSize: 13; framed: true; tip: backend.s.dice_one; enabled: model.canDice
                                          onClicked: { root.hold(); backend.rerollRun(model.runId) } }
                                IconBtn { icon: "play"; size: 24; iconSize: 12; framed: true; tip: backend.s.send_now
                                          onClicked: root.sendNow(model.runId, model.channel) }
                            }
                        }
                    }
                    Text { visible: (root.ov.queue || []).length === 0; text: backend.s.status_nothing; color: Theme.text2
                           font.pixelSize: Theme.fs; font.family: Theme.font; Layout.topMargin: 10 }
                }
            }
            // ── attention
            Card {
                Layout.fillWidth: true; Layout.preferredWidth: 640; Layout.alignment: Qt.AlignTop
                implicitHeight: aCol.implicitHeight + 28
                ColumnLayout {
                    id: aCol
                    anchors.fill: parent; anchors.margins: 16; spacing: 8
                    Text { text: backend.s.ov_attention; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold; font.family: Theme.font }
                    Repeater {
                        model: root.ov.attention || []
                        Rectangle {
                            Layout.fillWidth: true; radius: 8
                            implicitHeight: ai.implicitHeight + 24
                            color: modelData.kind === "error" ? Theme.errorBadgeBg : modelData.kind === "warn" ? Qt.rgba(Theme.warn.r, Theme.warn.g, Theme.warn.b, 0.14)
                                                                                                                : Theme.panelHeader
                            RowLayout {
                                id: ai
                                anchors.fill: parent; anchors.margins: 12; spacing: 12
                                Icon { name: modelData.kind === "info" ? "help" : "warn"; size: 18; stroke: 2; Layout.alignment: Qt.AlignTop
                                       color: modelData.kind === "error" ? Theme.errorText : modelData.kind === "warn" ? Theme.warn : Theme.info }
                                ColumnLayout {
                                    Layout.fillWidth: true; spacing: 3
                                    Text { text: modelData.title; color: Theme.text; font.pixelSize: Theme.fsText; font.weight: Font.DemiBold; font.family: Theme.font
                                           wrapMode: Text.WordWrap; Layout.fillWidth: true }
                                    Text { text: modelData.text; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                                    Row { spacing: 8; Layout.topMargin: 4
                                        Repeater { model: modelData.acts
                                            Btn { implicitHeight: 26; text: modelData.label; onClicked: root.action(modelData.key) } } }
                                }
                            }
                        }
                    }
                    RowLayout {
                        visible: (root.ov.attention || []).length === 0; spacing: 10
                        Icon { name: "check"; size: 18; stroke: 2.2; color: Theme.ok }
                        Text { text: backend.s.ov_all_ok; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
                    }
                }
            }
        }

        // ── quick actions
        GridLayout {
            Layout.fillWidth: true; columns: root.width > 980 ? 4 : 2; columnSpacing: 12; rowSpacing: 12
            Repeater {
                model: [{ icon: "plus", t: backend.s.add_channels, s: backend.s.ov_q_add, k: "add-chats" },
                        { icon: "dice", t: backend.s.spread_btn, s: backend.s.ov_q_spread, k: "spread" },
                        { icon: "calendar", t: backend.s.big_calendar_title, s: backend.s.ov_q_cal, k: "calendar" },
                        { icon: "bookmark", t: backend.s.tpl_title, s: backend.s.ov_q_tpl, k: "templates" }]
                Card {
                    Layout.fillWidth: true; implicitHeight: 62
                    color: qm.containsMouse ? Theme.hover : Theme.panel
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 12; spacing: 12
                        Rectangle { width: 34; height: 34; radius: 9; color: Theme.accentSoft
                                    Icon { anchors.centerIn: parent; name: modelData.icon; size: 17; stroke: 1.9; color: Theme.selText } }
                        ColumnLayout { spacing: 0; Layout.fillWidth: true
                            Text { text: modelData.t; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true }
                            Text { text: modelData.s; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true } }
                    }
                    MouseArea { id: qm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.action(modelData.k) }
                }
            }
        }
    }
}
