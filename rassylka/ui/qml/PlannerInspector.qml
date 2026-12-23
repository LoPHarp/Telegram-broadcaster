import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// The panel on the right of the Planner: today (next post, attention), a post, or a chat.
Rectangle {
    id: root
    property var act
    property int runId: 0
    property var runSnap: null            // the post as the grid saw it last
    property int chatId: 0
    signal action(string key)
    signal closeRun()
    signal openAd()
    signal openSchedule()
    color: Theme.panel
    readonly property var ov: backend.overview
    readonly property var nx: ov.next || ({})
    // fresh data of the open post (it may have been moved, sent or skipped meanwhile)
    readonly property var run: {
        backend.journalWatch
        if (!runId) return null
        var rs = runSnap ? backend.chatRuns(runSnap.cid, 80) : []
        for (var i = 0; i < rs.length; ++i) if (rs[i].id === runId) return rs[i]
        return runSnap
    }
    readonly property var chatRow: run ? ({ title: run.channel, avatar: run.avatar, initials: run.initials, color: run.color }) : null
    Rectangle { anchors.left: parent.left; width: 1; height: parent.height; color: Theme.line }

    Flickable {
        anchors.fill: parent; anchors.margins: 16; anchors.leftMargin: 17
        contentHeight: col.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
        ColumnLayout {
            id: col
            width: parent.width; spacing: 12

            // ── a post
            ColumnLayout {
                visible: root.run !== null
                Layout.fillWidth: true; spacing: 12
                RowLayout {
                    Layout.fillWidth: true; spacing: 10
                    Avatar { size: 36; source: root.chatRow ? root.chatRow.avatar : ""; initials: root.chatRow ? root.chatRow.initials : "?"
                             color: root.chatRow ? root.chatRow.color : "#4A5568" }
                    ColumnLayout { Layout.fillWidth: true; spacing: 0
                        Text { Layout.fillWidth: true; elide: Text.ElideRight; text: root.chatRow ? root.chatRow.title : ""; color: Theme.text
                               font.pixelSize: Theme.fsText; font.weight: Font.Bold; font.family: Theme.font }
                        Text { Layout.fillWidth: true; elide: Text.ElideRight; text: root.run ? root.run.statusText + (root.run.future ? " · " + (root.run.countdown || "") : "") : ""
                               color: root.run && root.run.status === "error" ? Theme.errorText : Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
                    IconBtn { icon: "close"; size: 24; iconSize: 12; onClicked: root.closeRun() }
                }
                Card {
                    flat: true; Layout.fillWidth: true; implicitHeight: whenCol.implicitHeight + 24
                    ColumnLayout { id: whenCol; x: 12; y: 12; width: parent.width - 24; spacing: 8
                        Cap { text: backend.s.pl_when }
                        RowLayout { visible: root.run && root.run.future && root.run.status === "planned"; Layout.fillWidth: true; spacing: 6
                            IconBtn { icon: "left"; size: 24; iconSize: 12; framed: true; tip: backend.s.jr_day_prev; onClicked: backend.stepRunDay(root.runId, -1) }
                            Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: root.run ? root.run.when : ""; elide: Text.ElideRight
                                   color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
                            IconBtn { icon: "right"; size: 24; iconSize: 12; framed: true; tip: backend.s.jr_day_next; onClicked: backend.stepRunDay(root.runId, 1) } }
                        RowLayout { visible: root.run && root.run.future && root.run.status === "planned"; Layout.fillWidth: true; spacing: 6
                            Item { Layout.fillWidth: true }
                            IconBtn { icon: "minus"; size: 24; iconSize: 10; framed: true; tip: backend.s.jr_min5; onClicked: backend.shiftRun(root.runId, -5) }
                            Field { implicitWidth: 70; implicitHeight: 26; center: true; monoFont: true; maximumLength: 5; text: root.run ? root.run.time : ""
                                    onAccepted: { backend.setRunTime(root.runId, text); focus = false }
                                    onActiveFocusChanged: if (!activeFocus) text = Qt.binding(function () { return root.run ? root.run.time : "" }) }
                            IconBtn { icon: "plus"; size: 24; iconSize: 10; framed: true; tip: backend.s.jr_plus5; onClicked: backend.shiftRun(root.runId, 5) }
                            Item { Layout.fillWidth: true } }
                        Text { visible: !(root.run && root.run.future && root.run.status === "planned"); text: root.run ? root.run.when : ""; color: Theme.text
                               font.pixelSize: Theme.fs; font.family: Theme.font }
                        Text { visible: !!(root.run && root.run.details) && !(root.run.future); Layout.fillWidth: true; wrapMode: Text.WordWrap
                               text: root.run ? root.run.details : ""; color: root.run && root.run.status === "error" ? Theme.errorText : Theme.text2
                               font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                    }
                }
                Btn { visible: root.run && root.run.future && root.run.status === "planned"; Layout.fillWidth: true; kind: "primary"; icon: "play"; text: backend.s.send_now
                      onClicked: root.act.sendNow(root.runId, root.chatRow ? root.chatRow.title : "") }
                Btn { visible: !!root.run && root.run.future === true && root.run.oneOff === true; Layout.fillWidth: true; icon: "pencil"; text: backend.s.post_edit
                      onClicked: root.act.addPost(root.run.cid, root.runId) }
                Btn { visible: root.run && root.run.future && root.run.status === "planned" && !root.run.oneOff; Layout.fillWidth: true; icon: "dice"; text: backend.s.reroll_time
                      enabled: !!root.run && root.run.canDice === true; tip: backend.s.dice_one; onClicked: backend.rerollRun(root.runId) }
                Btn { visible: root.run && root.run.future && root.run.status === "planned"; Layout.fillWidth: true; icon: "skip"; text: backend.s.ov_skip
                      onClicked: backend.skipRun(root.runId) }
                Btn { visible: !!(root.run && root.run.link); Layout.fillWidth: true; icon: "link"; text: backend.s.open_in_tg; onClicked: backend.openLink(root.run.link) }
                Btn { Layout.fillWidth: true; icon: "channel"; text: backend.s.pl_about_chat
                      onClicked: { backend.openChannel(root.run.cid); root.closeRun() } }
            }

            // ── a chat
            ChatDetails {
                visible: root.run === null && root.chatId !== 0
                Layout.fillWidth: true; Layout.preferredHeight: 520
                act: root.act
                onOpenAd: root.openAd()
                onOpenSchedule: root.openSchedule()
            }

            // ── today
            ColumnLayout {
                visible: root.run === null && root.chatId === 0
                Layout.fillWidth: true; spacing: 12
                ColumnLayout { spacing: 0
                    Text { text: backend.s.pl_today; color: Theme.text; font.pixelSize: Theme.fsText + 3; font.weight: Font.Bold; font.family: Theme.font }
                    Text { text: new Date().toLocaleDateString(Qt.locale(backend.lang === "ru" ? "ru_RU" : "en_US"), "dddd, d MMMM"); color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font } }
                Card {
                    flat: true; Layout.fillWidth: true; implicitHeight: nxCol.implicitHeight + 24
                    ColumnLayout { id: nxCol; x: 12; y: 12; width: parent.width - 24; spacing: 6
                        Cap { text: backend.s.ov_next }
                        Text { visible: root.ov.hasNext; text: root.nx.rel || ""; color: Theme.text; font.pixelSize: Math.round(24 * Theme.fontScale); font.weight: Font.Bold; font.family: Theme.font }
                        RowLayout { visible: root.ov.hasNext; spacing: 8
                            Avatar { size: 26; source: root.nx.avatar || ""; initials: root.nx.initials || "?"; color: root.nx.color || "#4A5568" }
                            ColumnLayout { spacing: 0; Layout.fillWidth: true
                                Text { text: root.nx.channel || ""; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true }
                                Text { text: (root.nx.when || "") + " · " + (root.nx.what || ""); color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font; elide: Text.ElideRight; Layout.fillWidth: true } } }
                        Text { visible: !root.ov.hasNext; text: backend.s.status_nothing; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
                        Flow { visible: root.ov.hasNext; spacing: 6; Layout.fillWidth: true     // the second button wraps in a narrow panel
                            Btn { kind: "primary"; implicitHeight: 28; icon: "play"; text: backend.s.send_now; onClicked: root.act.sendNow(root.nx.runId, root.nx.channel) }
                            Btn { implicitHeight: 28; text: backend.s.ov_skip; onClicked: backend.skipRun(root.nx.runId) } }
                    }
                }
                Cap { text: backend.s.ov_attention }
                Repeater {
                    model: root.ov.attention || []
                    Rectangle {
                        Layout.fillWidth: true; implicitHeight: att.implicitHeight + 22; radius: 8
                        color: modelData.kind === "error" ? Theme.errorBadgeBg : Theme.panelHeader
                        border.color: modelData.kind === "error" ? Theme.error : Theme.border
                        ColumnLayout { id: att; x: 12; y: 11; width: parent.width - 24; spacing: 4
                            Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: modelData.title; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
                            Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: modelData.text; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                            Flow { Layout.fillWidth: true; spacing: 6
                                Repeater { model: modelData.acts || []
                                           Btn { implicitHeight: 26; text: modelData.label; onClicked: root.action(modelData.key) } } } }
                    }
                }
                Text { visible: (root.ov.attention || []).length === 0; text: backend.s.ov_all_ok; color: Theme.ok; font.pixelSize: Theme.fs; font.family: Theme.font
                       Layout.fillWidth: true; width: parent.width; wrapMode: Text.WordWrap }
            }
        }
    }
}
