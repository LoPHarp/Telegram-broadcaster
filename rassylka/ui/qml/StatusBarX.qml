import QtQuick
import QtQuick.Layouts

// 22 px: connection, pause, active hours, keep-awake; errors, mode, RU / EN.
Rectangle {
    id: root
    signal errorsClicked()
    signal settingsClicked(int section)
    implicitHeight: 22
    color: Theme.panel
    Rectangle { width: parent.width; height: 1; color: Theme.line }
    component Cell: Text { color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
    RowLayout {
        anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
        spacing: 18
        Row {
            spacing: 6
            Rectangle { width: 7; height: 7; radius: 1; anchors.verticalCenter: parent.verticalCenter
                        color: backend.bar.connected ? Theme.ok : Theme.error }
            Cell { text: backend.bar.connected ? backend.s.tg_connected : backend.s.tg_offline }
        }
        // pause and active hours open their settings
        Cell { text: backend.bar.gap || ""; color: gapMa.containsMouse ? Theme.text : Theme.text2; font.underline: gapMa.containsMouse
               MouseArea { id: gapMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.settingsClicked(0) }
               Tip { text: backend.s.bar_change; shown: gapMa.containsMouse } }
        Cell { text: backend.bar.active || ""; color: actMa.containsMouse ? Theme.text : Theme.text2; font.underline: actMa.containsMouse
               MouseArea { id: actMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.settingsClicked(1) }
               Tip { text: backend.s.bar_change; shown: actMa.containsMouse } }
        Cell { visible: !!backend.bar.limit; text: backend.bar.limit || ""; color: limMa.containsMouse ? Theme.text : Theme.text2
               font.underline: limMa.containsMouse
               MouseArea { id: limMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.settingsClicked(0) }
               Tip { text: backend.s.bar_change; shown: limMa.containsMouse } }
        Cell { visible: backend.bar.awake === true; text: backend.s.bar_awake }
        Item { Layout.fillWidth: true }
        Cell {
            visible: backend.channelStats.errors > 0
            text: Theme.plural("errors", backend.channelStats.errors)
            color: errMa.containsMouse ? Theme.errorBadgeText : Theme.errorText
            MouseArea { id: errMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.errorsClicked() }
        }
        Row {
            Cell { text: "RU"; color: backend.lang === "ru" ? Theme.text : (ruMa.containsMouse ? Theme.textMenu : Theme.text2)
                   MouseArea { id: ruMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.setLang("ru") } }
            Cell { text: " / " }
            Cell { text: "EN"; color: backend.lang === "en" ? Theme.text : (enMa.containsMouse ? Theme.textMenu : Theme.text2)
                   MouseArea { id: enMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.setLang("en") } }
        }
    }
}
