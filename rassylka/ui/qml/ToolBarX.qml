import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// 36 px: main posting toggle, Simple|Detailed, actions, «Следующая: …».
Rectangle {
    id: root
    property var act
    readonly property bool detailed: backend.mode === "detailed"
    readonly property bool compact: width < (detailed ? 1390 : 1220)
    implicitHeight: 36
    color: Theme.panel
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }

    component Sep: Rectangle { implicitWidth: 1; implicitHeight: 18; color: Theme.borderStrong; Layout.leftMargin: 4; Layout.rightMargin: 4 }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 8; anchors.rightMargin: 8
        spacing: 6

        // main toggle as a button
        Item {
            implicitWidth: botRow.implicitWidth + 22; implicitHeight: 26
            Rectangle { anchors.fill: parent; radius: Theme.radius; color: botMa.containsMouse ? Theme.hover : Theme.bg; border.color: Theme.border }
            Row {
                id: botRow; anchors.centerIn: parent; spacing: 8
                Rectangle {
                    width: 26; height: 14; radius: Theme.radiusSmall; anchors.verticalCenter: parent.verticalCenter
                    color: backend.botEnabled ? Theme.accent : Theme.borderStrong
                    Rectangle { width: 10; height: 10; radius: 1; y: 2; x: backend.botEnabled ? 14 : 2
                                color: backend.botEnabled ? "white" : Theme.text2
                                Behavior on x { NumberAnimation { duration: Theme.d(150) } } }
                }
                Text { text: backend.s.tb_bot; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter }
                Text { text: backend.botEnabled ? backend.s.tb_bot_on : backend.s.tb_bot_off
                       color: backend.botEnabled ? Theme.ok : Theme.warn; font.pixelSize: Theme.fs; font.weight: Font.Medium
                       font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter }
            }
            MouseArea { id: botMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.toggleBot() }
        }
        Sep { }
        Btn { kind: "ghost"; implicitHeight: 26; icon: "plus"; text: backend.s.add_channels; compact: root.compact
              onClicked: root.act.addChannels() }
        Btn {
            id: testBtn
            kind: "ghost"; implicitHeight: 26; icon: "bookmark"; text: backend.s.test_saved; compact: root.compact
            enabled: !backend.editor.tooLong && !backend.editor.previewEmpty
            onClicked: backend.sendTest()
            // п.7.4: explanation with a short animation, shown on a longer hover
            HoverHandler { id: testHover; onHoveredChanged: hovered ? hint.start() : (hint.stop(), savedPop.close()) }
            Timer { id: hint; interval: 900; onTriggered: savedPop.open() }
            Popup {
                id: savedPop
                y: testBtn.height + 6; width: 300; padding: 10
                scale: Theme.zoom; transformOrigin: Popup.TopLeft
                closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
                background: Rectangle { color: Theme.panel; radius: Theme.radius; border.color: Theme.borderStrong }
                contentItem: Column {
                    spacing: 8
                    SavedAnim { width: parent.width }
                    Text { width: parent.width; text: backend.s.test_saved_i; wrapMode: Text.WordWrap; color: Theme.text
                           font.pixelSize: Theme.fs; font.family: Theme.font }
                }
            }
        }
        Btn { kind: "ghost"; implicitHeight: 26; icon: "dice"; text: backend.s.reroll_time; compact: root.compact
              enabled: backend.schedule.canReroll === true && !backend.schedule.needSelect
              onClicked: root.act.reroll() }
        Btn { visible: root.detailed; kind: "ghost"; implicitHeight: 26; icon: "check"; text: backend.s.apply_all_channels
              compact: root.compact; onClicked: root.act.applyAll() }
        Item { Layout.fillWidth: true }
        Rectangle {
            implicitHeight: 26; implicitWidth: nextRow.implicitWidth + 24
            Layout.maximumWidth: Math.max(160, root.width * 0.3)
            radius: Theme.radius; color: Theme.bg; border.color: Theme.border; clip: true
            Row {
                id: nextRow; anchors.verticalCenter: parent.verticalCenter; x: 12; spacing: 8
                Icon { name: "clock"; size: 13; stroke: 2; color: backend.bar.stopped ? Theme.warn : Theme.info; anchors.verticalCenter: parent.verticalCenter }
                Text { visible: !backend.bar.stopped && !backend.bar.nothing; text: backend.s.next_label; color: Theme.text2
                       font.pixelSize: Theme.fs; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter }
                Text { visible: !backend.bar.stopped && !backend.bar.nothing; text: backend.bar.nextWhen || ""; color: Theme.text
                       font.pixelSize: Theme.fsSmall; font.family: Theme.mono; anchors.verticalCenter: parent.verticalCenter }
                Text { text: backend.bar.stopped ? backend.s.status_stopped : backend.bar.nothing ? backend.s.status_nothing : (backend.bar.nextChannel || "")
                       color: backend.bar.stopped ? Theme.warn : Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font
                       anchors.verticalCenter: parent.verticalCenter }
            }
        }
    }
}
