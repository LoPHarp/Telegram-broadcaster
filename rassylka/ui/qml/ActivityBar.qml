import QtQuick
import QtQuick.Layouts

// 40 px column of tool-window icons.
Rectangle {
    id: root
    implicitWidth: 40
    color: "transparent"
    signal journalToggled()
    ColumnLayout {
        anchors.fill: parent
        anchors.topMargin: 6; anchors.bottomMargin: 6
        spacing: 2
        IconBtn { Layout.alignment: Qt.AlignHCenter; size: 30; iconSize: 18; icon: "list"; tip: backend.s.panel_channels
                  active: backend.layout.channelsOn; onClicked: backend.setLayout("channelsOn", !backend.layout.channelsOn) }
        IconBtn { Layout.alignment: Qt.AlignHCenter; size: 30; iconSize: 18; icon: "calendar"; tip: backend.s.big_calendar_title
                  active: backend.activeTab === "calendar"
                  onClicked: backend.activeTab === "calendar" ? backend.closeTab("calendar") : backend.activateTab("calendar") }
        IconBtn { Layout.alignment: Qt.AlignHCenter; size: 30; iconSize: 18; icon: "chart"; tip: backend.s.stats_title
                  active: backend.activeTab === "stats"
                  onClicked: backend.activeTab === "stats" ? backend.closeTab("stats") : backend.activateTab("stats") }
        IconBtn { Layout.alignment: Qt.AlignHCenter; size: 30; iconSize: 18; icon: "doc"; tip: backend.s.journal
                  active: backend.layout.journalOn; dot: backend.unseenErrors > 0; onClicked: root.journalToggled() }
        IconBtn { Layout.alignment: Qt.AlignHCenter; size: 30; iconSize: 18; icon: "user"; tip: backend.s.account
                  active: backend.activeTab === "account"
                  onClicked: backend.activeTab === "account" ? backend.closeTab("account") : backend.activateTab("account") }
        Item { Layout.fillHeight: true }
        IconBtn { Layout.alignment: Qt.AlignHCenter; size: 30; iconSize: 18; icon: "sliders"; tip: backend.s.settings
                  active: backend.activeTab === "settings"
                  onClicked: backend.activeTab === "settings" ? backend.closeTab("settings") : backend.activateTab("settings") }
    }
}
