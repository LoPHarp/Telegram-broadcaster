import QtQuick
import QtQuick.Layouts

// Step 2 «Расписание»: whose schedule | the rules of the chosen schedule | month with the proposed auto-spread.
RowLayout {
    id: root
    signal backRequested()
    property alias props: props
    spacing: 14
    Card {
        Layout.fillHeight: true; Layout.preferredWidth: Math.max(380, Math.min(470, root.width * 0.36)); clip: true
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 1; spacing: 0
            RowLayout {
                Layout.fillWidth: true; Layout.margins: 10; Layout.bottomMargin: 2; spacing: 8
                Text { text: backend.s.pt_for; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
                ComboX {
                    id: forBox
                    Layout.fillWidth: true; implicitHeight: 30
                    textRole: "title"
                    model: backend.scheduleTargets
                    function sync() { for (var i = 0; i < model.length; ++i) if (model[i].key === backend.activeTab) { currentIndex = i; return } currentIndex = 0 }
                    Component.onCompleted: sync()
                    onModelChanged: sync()
                    onActivated: (i) => backend.activateTab(model[i].key)
                    // после выбора пользователем привязка currentIndex рвётся — следим за активной вкладкой сами
                    Connections { target: backend; function onTabsChanged() { forBox.sync() } }
                }
            }
            PropertiesPanel { id: props; publicationSection: false; Layout.fillWidth: true; Layout.fillHeight: true; onBackRequested: root.backRequested() }
        }
    }
    ColumnLayout {
        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10
        SpreadBar { Layout.fillWidth: true }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            Btn { icon: "dice"; text: backend.s.spread_btn; implicitHeight: 28; tip: backend.s.spread_btn_tip
                  visible: !backend.spread.active; onClicked: backend.startSpread() }
            Item { Layout.fillWidth: true }
        }
        Card { Layout.fillWidth: true; Layout.fillHeight: true; clip: true
               PlanCalendar { anchors.fill: parent; anchors.margins: 1; color: "transparent" } }
    }
}
