import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Bottom tool window «Журнал» (REDESIGN §2.1). Updates live from the scheduler.
Rectangle {
    id: root
    property int tab: 0      // 0 upcoming, 1 history, 2 problems
    property alias chFilter: chFilter
    signal closeRequested()
    signal sendNowRequested(int runId, string channel)
    signal addPostRequested(int runId)
    signal editQueueRequested()
    color: Theme.panel
    readonly property var cols: [0.2, 0.24, 0.18, 0.38]
    onTabChanged: if (tab > 0) backend.markErrorsSeen()
    Rectangle { width: parent.width; height: 1; color: Theme.line; z: 2 }

    component TabBtn: Item {
        id: tb
        property int idx: 0
        property string label: ""
        property string count: ""
        property bool badge: false
        implicitWidth: tr.implicitWidth + 20; implicitHeight: 30
        readonly property bool cur: root.tab === idx
        Row {
            id: tr; anchors.centerIn: parent; spacing: 6
            Text { text: tb.label; color: tb.cur ? Theme.text : (tma.containsMouse ? Theme.text : Theme.text2)
                   font.pixelSize: Theme.fs; font.family: Theme.font; font.weight: tb.cur ? Font.DemiBold : Font.Normal
                   anchors.verticalCenter: parent.verticalCenter }
            Text { visible: !tb.badge && tb.count !== ""; text: tb.count; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                   anchors.verticalCenter: parent.verticalCenter }
            Rectangle { visible: tb.badge; implicitWidth: bc.implicitWidth + 10; implicitHeight: 15; radius: Theme.radiusSmall
                        color: Theme.errorBadgeBg; anchors.verticalCenter: parent.verticalCenter
                        Text { id: bc; anchors.centerIn: parent; text: tb.count; color: Theme.errorBadgeText; font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; color: Theme.accent; visible: tb.cur }
        MouseArea { id: tma; anchors.fill: parent; hoverEnabled: true; onClicked: root.tab = tb.idx }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.topMargin: 1
        spacing: 0
        RowLayout {
            Layout.fillWidth: true; Layout.preferredHeight: 30
            Layout.leftMargin: 8; Layout.rightMargin: 8
            spacing: 0
            TabBtn { idx: 0; label: backend.s.upcoming; count: String(backend.upcomingModel.count) }
            TabBtn { idx: 1; label: backend.s.history }
            TabBtn { idx: 2; label: backend.s.problems; count: String(backend.problemModel.count); badge: backend.problemModel.count > 0 }
            Item { Layout.fillWidth: true }
            Btn { icon: "plus"; text: backend.s.post_add; implicitHeight: 24; Layout.rightMargin: 6; onClicked: root.addPostRequested(0) }
            Btn { icon: "pencil"; text: backend.s.queue_edit; implicitHeight: 24; Layout.rightMargin: 8; onClicked: root.editQueueRequested() }
            ComboX { id: chFilter; bare: true; textRole: "title"; model: backend.journalChannels; currentIndex: backend.journalChannelIndex
                     onActivated: (i) => backend.setJournalChannel(backend.journalChannels[i].id) }
            ComboX { bare: true; textRole: "title"; model: backend.journalStatuses; currentIndex: backend.journalStatusIndex
                     onActivated: (i) => backend.setJournalStatus(backend.journalStatuses[i].id) }
            Item { width: 6; height: 1 }
            IconBtn { icon: "close"; size: 24; iconSize: 12; tip: backend.s.journal_close; onClicked: root.closeRequested() }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.line }
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true
            color: Theme.bg
            clip: true
            Rectangle {
                id: thead
                width: parent.width; height: Theme.rowH; color: Theme.panelHeader
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.lineInner }
                Row {
                    anchors.fill: parent
                    Repeater {
                        model: [backend.s.col_when, backend.s.col_channel, backend.s.col_status, backend.s.col_details]
                        Text { width: thead.width * root.cols[index]; height: Theme.rowH; leftPadding: 12; verticalAlignment: Text.AlignVCenter
                               text: modelData; color: Theme.text2; font.pixelSize: Theme.fs; font.weight: Font.Medium; font.family: Theme.font }
                    }
                }
            }
            StackLayout {
                id: jStack
                anchors.top: thead.bottom; anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                currentIndex: root.tab
                onCurrentIndexChanged: if (Theme.anim) tabFade.restart()
                NumberAnimation { id: tabFade; target: jStack; property: "opacity"; from: 0.2; to: 1; duration: Theme.d(150) }
                ListView {
                    id: upList
                    clip: true
                    model: backend.upcomingModel
                    boundsBehavior: Flickable.StopAtBounds
                    add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(220); easing.type: Easing.OutCubic } }
                    remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.d(160) } }
                    displaced: Transition { NumberAnimation { property: "y"; duration: Theme.d(220); easing.type: Easing.OutCubic } }
                    ScrollBar.vertical: ScrollBar { width: 6 }
                    delegate: JournalRow { width: upList.width; cols: root.cols; d: model
                                           onSendNow: root.sendNowRequested(model.id, model.channel) }
                    // recent finished ones under the upcoming, like the mock-up
                    footer: Column {
                        width: upList.width
                        Text { visible: upList.count === 0; text: backend.s.journal_empty_up; color: Theme.text2; height: Theme.rowH
                               leftPadding: 12; verticalAlignment: Text.AlignVCenter; font.pixelSize: Theme.fs; font.family: Theme.font }
                        Repeater {
                            model: backend.recentHistory
                            delegate: JournalRow { width: upList.width; cols: root.cols; d: modelData }
                        }
                    }
                }
                ListView {
                    id: histList
                    clip: true
                    model: backend.historyModel
                    boundsBehavior: Flickable.StopAtBounds
                    add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(220); easing.type: Easing.OutCubic } }
                    remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.d(160) } }
                    displaced: Transition { NumberAnimation { property: "y"; duration: Theme.d(220); easing.type: Easing.OutCubic } }
                    ScrollBar.vertical: ScrollBar { width: 6 }
                    delegate: JournalRow { width: histList.width; cols: root.cols; d: model }
                    footer: Text { visible: histList.count === 0; text: backend.s.journal_empty_hist; color: Theme.text2; height: Theme.rowH
                                   leftPadding: 12; verticalAlignment: Text.AlignVCenter; font.pixelSize: Theme.fs; font.family: Theme.font }
                }
                ListView {
                    id: probList
                    clip: true
                    model: backend.problemModel
                    boundsBehavior: Flickable.StopAtBounds
                    add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(220); easing.type: Easing.OutCubic } }
                    remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.d(160) } }
                    displaced: Transition { NumberAnimation { property: "y"; duration: Theme.d(220); easing.type: Easing.OutCubic } }
                    ScrollBar.vertical: ScrollBar { width: 6 }
                    delegate: JournalRow { width: probList.width; cols: root.cols; d: model }
                    footer: Text { visible: probList.count === 0; text: backend.s.journal_empty_problems; color: Theme.text2; height: Theme.rowH
                                   leftPadding: 12; verticalAlignment: Text.AlignVCenter; font.pixelSize: Theme.fs; font.family: Theme.font }
                }
            }
        }
    }
}
