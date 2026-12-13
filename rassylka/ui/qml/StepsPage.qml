import QtQuick
import QtQuick.Layouts

// The two steps of an announcement in one frame: step strip, «Объявление» or «Расписание», and the bottom bar with
// «Далее: расписание» at the bottom right. Used by the Planner and the Messenger layouts.
ColumnLayout {
    id: root
    property var act
    property int step: 0
    property bool showLibrary: true
    property string title: ""                    // whose announcement it is
    property alias editor: ads.editor
    property alias props: sched.props
    signal done()
    signal backToStart()
    spacing: 0

    Rectangle {
        Layout.fillWidth: true; Layout.preferredHeight: Math.round(46 * Theme.grow); color: "transparent"
        Row {
            x: 24; anchors.verticalCenter: parent.verticalCenter; spacing: 10
            Repeater {
                model: [backend.s.step_ad, backend.s.step_schedule]
                Row {
                    spacing: 10
                    Icon { visible: index > 0; name: "chevronRight"; size: 13; stroke: 2; color: Theme.text3; anchors.verticalCenter: parent.verticalCenter }
                    Rectangle {
                        implicitWidth: sr.implicitWidth + 22; implicitHeight: 28; radius: 14
                        readonly property bool cur: root.step === index
                        color: cur ? Theme.accentSoft : (sm.containsMouse ? Theme.hover : "transparent")
                        border.color: cur ? Theme.accent : Theme.border
                        Row { id: sr; anchors.centerIn: parent; spacing: 7
                            Rectangle { width: 18; height: 18; radius: 9; anchors.verticalCenter: parent.verticalCenter
                                        color: parent.parent.cur ? Theme.accent : Theme.bg; border.color: Theme.borderStrong
                                        Text { anchors.centerIn: parent; text: index + 1; font.pixelSize: Theme.fsSmall; font.bold: true; font.family: Theme.font
                                               color: parent.parent.parent.cur ? Theme.accentText : Theme.text } }
                            Text { text: modelData; font.pixelSize: Theme.fs; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter
                                   font.weight: parent.parent.cur ? Font.DemiBold : Font.Normal; color: parent.parent.cur ? Theme.text : Theme.text2 } }
                        MouseArea { id: sm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.step = index }
                    }
                }
            }
            Text { anchors.verticalCenter: parent.verticalCenter; leftPadding: 16; text: root.title
                   color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
        }
    }
    Item {
        Layout.fillWidth: true; Layout.fillHeight: true
        AdsStep { id: ads; anchors.fill: parent; anchors.leftMargin: 24; anchors.rightMargin: 24; anchors.bottomMargin: 12
                  visible: root.step === 0; act: root.act; showLibrary: root.showLibrary }
        ScheduleStep { id: sched; anchors.fill: parent; anchors.leftMargin: 24; anchors.rightMargin: 24; anchors.bottomMargin: 12
                       visible: root.step === 1; onBackRequested: root.step = 0 }
    }
    Rectangle {
        Layout.fillWidth: true; Layout.preferredHeight: Math.round(56 * Theme.grow); color: Theme.panel
        Rectangle { width: parent.width; height: 1; color: Theme.line }
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 24; anchors.rightMargin: 24; spacing: 10
            Text { Layout.fillWidth: true; elide: Text.ElideRight; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
                   text: root.step === 0 ? backend.s.pt_step_hint_ad : backend.s.pt_step_hint_sched }
            Btn { visible: root.step === 0 && backend.mode === "detailed"; icon: "check"; implicitHeight: 32; text: backend.s.apply_all_channels
                  onClicked: root.act.applyAll() }
            Btn { visible: root.step === 1; text: "←  " + backend.s.step_back; implicitHeight: 32; onClicked: root.step = 0 }
            Btn { visible: root.step === 0; kind: "primary"; implicitHeight: 32; text: backend.s.step_next + "  →"; onClicked: root.step = 1 }
            Btn { visible: root.step === 1; kind: "primary"; implicitHeight: 32; icon: "check"; text: backend.s.pt_done; onClicked: root.done() }
        }
    }
}
