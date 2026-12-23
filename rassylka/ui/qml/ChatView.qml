import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// A chat of the Messenger layout: its posts as bubbles — what already went out and, dashed, what is still planned.
// The general text shows its variants; «Избранное» is where tests go.
Item {
    id: root
    property var act
    property int cid: 0                  // 0 = the general text
    property bool fav: false
    property bool infoOn: false
    signal editAd()
    signal editSchedule()
    signal infoToggled()
    readonly property var runs: { backend.journalWatch; backend.channelsWatch; backend.spreadWatch; return cid ? backend.chatRuns(cid, 40) : [] }
    readonly property var variants: { backend.editorWatch; backend.channelsWatch; return cid || fav ? [] : backend.variantTexts(0) }
    readonly property var info: backend.selectedInfo

    component Chip: Rectangle {
        id: chip
        property string text: ""
        property string icon: ""
        property bool danger: false
        signal clicked()
        implicitHeight: 26; implicitWidth: cr.implicitWidth + 18; radius: 13
        color: cm.containsMouse ? Theme.hover : "transparent"
        border.color: danger ? Theme.error : Theme.accent
        scale: cm.pressed ? 0.95 : cm.containsMouse ? 1.04 : 1
        Behavior on scale { NumberAnimation { duration: Theme.d(100); easing.type: Easing.OutCubic } }
        Behavior on color { ColorAnimation { duration: Theme.d(120) } }
        Row { id: cr; anchors.centerIn: parent; spacing: 5
            Icon { visible: chip.icon !== ""; name: chip.icon; size: 12; stroke: 2; color: chip.danger ? Theme.errorText : Theme.tgLink; anchors.verticalCenter: parent.verticalCenter }
            Text { text: chip.text; color: chip.danger ? Theme.errorText : Theme.tgLink; font.pixelSize: Theme.fsSmall; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter } }
        MouseArea { id: cm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: chip.clicked() }
    }

    ColumnLayout {
        anchors.fill: parent; spacing: 0
        // ── header
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: Math.round(58 * Theme.grow); color: Theme.panel
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 14; spacing: 12
                Rectangle { visible: root.cid === 0; implicitWidth: 38; implicitHeight: 38; radius: 19; color: root.fav ? "#2AABEE" : Theme.accent
                            Icon { anchors.centerIn: parent; name: root.fav ? "bookmark" : "megaphone"; size: 19; stroke: 2; color: "white" } }
                Avatar { visible: root.cid !== 0; size: 38; source: backend.selectedInfo.avatar || ""; initials: backend.selectedInfo.initials || "?"
                         color: backend.selectedInfo.color || "#4A5568" }
                ColumnLayout { spacing: 0; Layout.fillWidth: true
                    Text { Layout.fillWidth: true; elide: Text.ElideRight; font.pixelSize: Theme.fsText + 1; font.weight: Font.Bold; font.family: Theme.font; color: Theme.text
                           text: root.fav ? backend.s.ms_saved : root.cid ? backend.selectedTitle : backend.s.tab_general }
                    Text { Layout.fillWidth: true; elide: Text.ElideRight; font.pixelSize: Theme.fsSmall; font.family: Theme.font; color: Theme.text2
                           text: root.fav ? backend.s.ms_saved_sub : root.cid ? (root.info.sub || "") : Theme.tr("ad_used_n", [backend.channelStats.total - backend.channelStats.ownCount]) } }
                Text { visible: root.cid !== 0; text: backend.s.ms_in_mailing; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
                Toggle { visible: root.cid !== 0; checked: root.info.enabled === true; onToggled: (v) => backend.setChannelEnabled(root.cid, v) }
                Btn { icon: "bookmark"; text: backend.s.test_saved; compact: true; tip: backend.s.test_saved; implicitHeight: 30
                      enabled: !backend.editor.tooLong && !backend.editor.previewEmpty; onClicked: backend.sendTest() }
                IconBtn { visible: root.cid !== 0; icon: "menu"; size: 30; iconSize: 16; tip: backend.s.ms_info; active: root.infoOn; onClicked: root.infoToggled() }
            }
        }

        // ── the conversation
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true; color: Theme.tgBg
            // posts of a chat
            ListView {
                id: list
                anchors.fill: parent; visible: root.cid !== 0
                clip: true; boundsBehavior: Flickable.StopAtBounds
                layer.enabled: Theme.softLayer       // the software renderer does not clip line icons
                topMargin: 14; bottomMargin: 14
                model: root.runs
                ScrollBar.vertical: ScrollBar { width: 6 }
                function jump() {
                    var first = -1
                    for (var i = 0; i < root.runs.length; ++i) if (root.runs[i].future) { first = i; break }
                    if (first < 0) positionViewAtEnd()
                    else positionViewAtIndex(first, ListView.Center)
                }
                Timer { id: settle; interval: 90; onTriggered: list.jump() }
                onModelChanged: settle.restart()
                Component.onCompleted: settle.restart()
                delegate: Column {
                    id: dl
                    width: list.width; spacing: 6
                    readonly property var r: modelData
                    readonly property bool newDay: index === 0 || root.runs[index - 1].dayIso !== r.dayIso
                    readonly property bool bad: r.status === "error"
                    readonly property bool gone: r.status === "skipped"
                    // the first planned post: where the history ends
                    Rectangle { visible: dl.newDay; anchors.horizontalCenter: parent.horizontalCenter; implicitWidth: dt.implicitWidth + 20; height: 22; radius: 11
                                color: Qt.rgba(0, 0, 0, 0.28)
                                Text { id: dt; anchors.centerIn: parent; text: dl.r.when.split(" ").slice(0, 3).join(" ").replace(/,$/, ""); color: "white"
                                       font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
                    // skipped: a system line
                    Rectangle { visible: dl.gone; anchors.horizontalCenter: parent.horizontalCenter; implicitWidth: sk.implicitWidth + 20; height: 22; radius: 11
                                color: Qt.rgba(0, 0, 0, 0.28)
                                Text { id: sk; anchors.centerIn: parent; text: dl.r.time + " · " + dl.r.statusText + (dl.r.details ? " · " + dl.r.details : ""); color: "white"
                                       font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
                    Item {
                        visible: !dl.gone
                        width: parent.width; height: bub.height
                        Rectangle {
                            id: bub
                            anchors.right: parent.right; anchors.rightMargin: 28
                            width: Math.min(parent.width * 0.66, 520); height: bc.implicitHeight + 22; radius: 14
                            color: dl.bad ? Theme.errorBadgeBg : Theme.tgBubble
                            opacity: dl.r.future ? 0.95 : 1
                            DashedBox { visible: dl.r.future; anchors.fill: parent; r: 14; color: Theme.accent }
                            ColumnLayout {
                                id: bc
                                x: 12; y: 10; width: parent.width - 24; spacing: 6
                                RowLayout { Layout.fillWidth: true; spacing: 6
                                    Icon { visible: dl.r.future; name: "clock"; size: 12; stroke: 2; color: Theme.tgLink }
                                    Text { text: dl.r.ownText ? backend.s.one_off_own : (dl.r.oneOff ? backend.s.one_off + " · " : "") + Theme.tr("variant_short", [dl.r.variant + 1])
                                           color: Theme.tgLink; font.pixelSize: Theme.fsSmall; font.weight: Font.DemiBold; font.family: Theme.font }
                                    Item { Layout.fillWidth: true }
                                    Text { visible: dl.r.future; text: dl.r.countdown || ""; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
                                Text { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.WordWrap; maximumLineCount: 6; elide: Text.ElideRight
                                       text: dl.r.text || ""; color: Theme.tgText; font.pixelSize: Theme.fsText; font.family: Theme.font }
                                Text { visible: dl.bad; Layout.fillWidth: true; wrapMode: Text.WordWrap; text: dl.r.details || dl.r.errorText || ""
                                       color: Theme.errorText; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                                RowLayout { Layout.fillWidth: true; spacing: 8
                                    Item { Layout.fillWidth: true }
                                    Text { visible: !!dl.r.viewsText; text: dl.r.viewsText; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                                    Text { text: dl.r.time; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                                    Icon { visible: !dl.r.future && !dl.bad; name: "check"; size: 12; stroke: 2.4; color: Theme.tgLink }
                                    Icon { visible: dl.bad; name: "warn"; size: 12; stroke: 2.2; color: Theme.error } }
                                // a planned post: what can be done with it
                                Flow { visible: dl.r.future && dl.r.status === "planned"; Layout.fillWidth: true; spacing: 6
                                    Chip { visible: dl.r.oneOff === true; icon: "pencil"; text: backend.s.post_edit_short; onClicked: root.act.addPost(root.cid, dl.r.id) }
                                    Chip { icon: "play"; text: backend.s.send_now; onClicked: root.act.sendNow(dl.r.id, backend.selectedTitle) }
                                    Chip { icon: "left"; text: backend.s.jr_day_prev; onClicked: backend.stepRunDay(dl.r.id, -1) }
                                    Chip { icon: "right"; text: backend.s.jr_day_next; onClicked: backend.stepRunDay(dl.r.id, 1) }
                                    Chip { visible: dl.r.canDice === true; icon: "dice"; text: backend.s.reroll_time; onClicked: backend.rerollRun(dl.r.id) }
                                    Chip { text: "−5"; onClicked: backend.shiftRun(dl.r.id, -5) }
                                    Chip { text: "+5"; onClicked: backend.shiftRun(dl.r.id, 5) }
                                    Chip { icon: "skip"; text: backend.s.ov_skip; onClicked: backend.skipRun(dl.r.id) } }
                                Flow { visible: !dl.r.future && !!dl.r.link; Layout.fillWidth: true; spacing: 6
                                    Chip { icon: "link"; text: backend.s.open_in_tg; onClicked: backend.openLink(dl.r.link) } }
                            }
                        }
                    }
                }
                Text { visible: root.runs.length === 0; anchors.centerIn: parent; text: backend.s.ms_no_posts; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
            }
            // the general text: its variants
            ListView {
                anchors.fill: parent; visible: root.cid === 0 && !root.fav
                clip: true; boundsBehavior: Flickable.StopAtBounds; topMargin: 14; bottomMargin: 14; spacing: 10
                model: root.variants
                ScrollBar.vertical: ScrollBar { width: 6 }
                header: Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; bottomPadding: 8; text: backend.s.ms_variants_title; color: Theme.text2
                               font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                delegate: Item {
                    width: ListView.view.width; height: vb.height
                    Rectangle { id: vb; anchors.right: parent.right; anchors.rightMargin: 28; width: Math.min(parent.width * 0.66, 520); height: vc.implicitHeight + 22; radius: 14; color: Theme.tgBubble
                        ColumnLayout { id: vc; x: 12; y: 10; width: parent.width - 24; spacing: 6
                            Text { text: Theme.tr("variant_short", [modelData.index + 1]); color: Theme.tgLink; font.pixelSize: Theme.fsSmall; font.weight: Font.DemiBold; font.family: Theme.font }
                            Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; maximumLineCount: 8; elide: Text.ElideRight; text: modelData.text
                                   color: Theme.tgText; font.pixelSize: Theme.fsText; font.family: Theme.font } } }
                }
            }
            // «Избранное»
            Column {
                visible: root.fav; anchors.centerIn: parent; width: Math.min(parent.width - 60, 440); spacing: 14
                Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: 64; height: 64; radius: 32; color: "#2AABEE"
                            Icon { anchors.centerIn: parent; name: "bookmark"; size: 30; stroke: 2; color: "white" } }
                Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; text: backend.s.ms_saved_body; color: Theme.text
                       font.pixelSize: Theme.fsText; font.family: Theme.font }
                Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; text: backend.s.test_saved_i; color: Theme.text2
                       font.pixelSize: Theme.fs; font.family: Theme.font }
            }
        }

        // ── actions at the bottom (instead of the message box: the announcement and its schedule are the two steps)
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: Math.round(56 * Theme.grow); color: Theme.panel
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 18; spacing: 10
                Text { visible: root.cid !== 0 && root.runs.some(function (r) { return r.future }); text: backend.s.ms_planned_hint; color: Theme.text3
                       font.pixelSize: Theme.fsSmall; font.family: Theme.font; Layout.fillWidth: true; elide: Text.ElideRight }
                Item { visible: !(root.cid !== 0 && root.runs.some(function (r) { return r.future })); Layout.fillWidth: true }
                Btn { objectName: "addPost"; visible: root.cid !== 0; icon: "plus"; text: backend.s.post_add; implicitHeight: 32; onClicked: root.act.addPost(root.cid) }
                Btn { icon: "doc"; text: backend.s.tpl_title; implicitHeight: 32; onClicked: root.act.templates(false) }
                Btn { icon: "clock"; text: backend.s.step_schedule; implicitHeight: 32; onClicked: root.editSchedule() }
                Btn { kind: "primary"; icon: "pencil"; text: root.fav ? backend.s.step_ad : backend.s.ms_edit_ad; implicitHeight: 32; onClicked: root.editAd() }
            }
        }
    }
}
