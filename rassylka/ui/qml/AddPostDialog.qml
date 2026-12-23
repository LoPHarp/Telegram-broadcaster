import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

// «Добавить пост»: one publication at a time of its own, next to what the schedule plans. The same dialog changes such a post.
ModalPopup {
    id: d
    width: 800
    property int runId: 0
    property int cid: 0
    property var chats: []
    property var choices: []
    property int choice: -1             // -1 the next variant in turn, n a variant, -2 a new text
    property var files: []
    property string day: ""             // YYYY-MM-DD
    property string time: "12:00"
    property date month: new Date()
    property string problem: ""
    readonly property real left: 440

    function iso(dt) { return Qt.formatDate(dt, "yyyy-MM-dd") }
    function ask(c, run) {
        var p = backend.postDraft(c || 0, run || 0)
        if (p.chats.length === 0 && !p.runId) return false
        runId = p.runId; chats = p.chats; cid = p.cid; day = p.date; time = p.time
        choices = backend.postChoices(cid)
        choice = choices.some(function (x) { return x.key === p.choice }) ? p.choice : choices[0].key
        body.text = p.text; files = p.files; problem = ""
        showMonth()
        open()
        return true
    }
    function showMonth() { var q = day.split("-"); month = new Date(+q[0], +q[1] - 1, 1) }
    function setChat(c) {
        cid = c
        choices = backend.postChoices(c)
        if (!choices.some(function (x) { return x.key === choice })) choice = choices[0].key
        problem = ""
    }
    function inMinutes(n) {
        var t = new Date(Date.now() + n * 60000)
        day = iso(t); time = Qt.formatTime(t, "HH:mm"); showMonth(); problem = ""
    }
    function addFiles(urls) {
        var have = files.map(function (f) { return f.path })
        files = files.concat(backend.pickedFiles(urls).filter(function (f) { return have.indexOf(f.path) < 0 }))
        problem = ""
    }
    function save() {
        tm.commit()
        problem = backend.savePost(runId, cid, day, time, choice, body.text, files.map(function (f) { return f.path }))
        if (problem === "") close()
        else if (Theme.anim) nudge.restart()
    }
    SequentialAnimation { id: nudge
        NumberAnimation { target: warnT; property: "x"; to: 6; duration: 50 }
        NumberAnimation { target: warnT; property: "x"; to: -5; duration: 60 }
        NumberAnimation { target: warnT; property: "x"; to: 0; duration: 70 } }
    FileDialog { id: fd; fileMode: FileDialog.OpenFiles; title: backend.s.post_files; onAccepted: d.addFiles(selectedFiles) }

    contentItem: ColumnLayout {
        spacing: 12
        RowLayout {
            Layout.fillWidth: true; Layout.leftMargin: 20; Layout.rightMargin: 12; Layout.topMargin: 14
            ColumnLayout { spacing: 2; Layout.fillWidth: true
                Text { text: d.runId ? backend.s.post_edit : backend.s.post_add; color: Theme.text; font.pixelSize: 16; font.weight: Font.DemiBold; font.family: Theme.font }
                Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: backend.s.post_sub; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
            IconBtn { icon: "close"; size: 26; iconSize: 12; Layout.alignment: Qt.AlignTop; onClicked: d.close() }
        }
        RowLayout {
            Layout.fillWidth: true; Layout.leftMargin: 20; Layout.rightMargin: 20; spacing: 22
            // ── what and where
            ColumnLayout {
                Layout.preferredWidth: d.left; Layout.alignment: Qt.AlignTop; spacing: 8
                Cap { text: backend.s.post_chat }
                ComboX { objectName: "postChat"; Layout.fillWidth: true; implicitHeight: 32; textRole: "title"; model: d.chats; enabled: d.runId === 0
                         currentIndex: { for (var i = 0; i < d.chats.length; ++i) if (d.chats[i].id === d.cid) return i; return -1 }
                         onActivated: (i) => d.setChat(d.chats[i].id) }
                Cap { text: backend.s.post_what; Layout.topMargin: 4 }
                ListView {
                    id: opts
                    Layout.fillWidth: true; Layout.preferredHeight: Math.min(contentHeight, d.choice === -2 ? 122 : 268)
                    Behavior on Layout.preferredHeight { NumberAnimation { duration: Theme.d(180); easing.type: Easing.OutCubic } }
                    clip: true; spacing: 6; boundsBehavior: Flickable.StopAtBounds
                    layer.enabled: Theme.softLayer
                    ScrollBar.vertical: ScrollBar { width: 6 }
                    // the chosen one stays in sight while the list gets shorter
                    onHeightChanged: { var c = d.choice; for (var i = 0; i < d.choices.length; ++i) if (d.choices[i].key === c) positionViewAtIndex(i, ListView.Contain) }
                    model: d.choices
                    delegate: Rectangle {
                        id: op
                        readonly property bool on: d.choice === modelData.key
                        objectName: "postChoice" + modelData.key
                        width: ListView.view.width - 10; height: oc.implicitHeight + 16; radius: 8
                        color: on ? Theme.accentSoft : om.containsMouse ? Theme.hover : Theme.bg
                        border.color: on ? Theme.accent : Theme.border
                        Behavior on color { ColorAnimation { duration: Theme.d(120) } }
                        Rectangle { id: dot; x: 12; y: 10; width: 16; height: 16; radius: 8; color: "transparent"; border.color: op.on ? Theme.accent : Theme.borderStrong; border.width: 1.5
                                    Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: Theme.accent; scale: op.on ? 1 : 0
                                                Behavior on scale { NumberAnimation { duration: Theme.d(140); easing.type: Easing.OutBack } } } }
                        Column { id: oc; x: 38; y: 8; width: parent.width - 50; spacing: 2
                            Item { width: parent.width; height: on1.implicitHeight
                                Text { id: on1; width: parent.width - fl.width - 8; elide: Text.ElideRight; text: modelData.label; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
                                Text { id: fl; anchors.right: parent.right; text: modelData.files || ""; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
                            Text { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; color: Theme.text2
                                   text: modelData.key === -1 ? backend.s.post_in_turn_i : modelData.text.replace(/\n+/g, " "); font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
                        MouseArea { id: om; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: { d.choice = modelData.key; d.problem = ""; if (modelData.key === -2) body.forceActiveFocus() } }
                    }
                }
                // a text of its own
                ScrollView {
                    visible: d.choice === -2
                    Layout.fillWidth: true; Layout.preferredHeight: 116
                    background: Rectangle { color: Theme.bg; radius: Theme.radius; border.color: body.activeFocus ? Theme.accent : Theme.border }
                    TextArea { id: body; objectName: "postText"; wrapMode: TextEdit.Wrap; color: Theme.text; placeholderText: backend.s.post_text_ph; placeholderTextColor: Theme.text3
                               selectByMouse: true; selectionColor: Theme.accent; font.pixelSize: Theme.fsText; font.family: Theme.font; background: null
                               onTextChanged: d.problem = "" }
                }
                Flow {
                    visible: d.choice === -2
                    Layout.fillWidth: true; spacing: 8
                    Repeater {
                        model: d.files
                        Rectangle { width: 62; height: 62; radius: 6; color: Theme.bg; border.color: Theme.border
                            MediaTile { visible: modelData.kind !== "document"; anchors.fill: parent; att: modelData }
                            Column { visible: modelData.kind === "document"; anchors.centerIn: parent; spacing: 2
                                Icon { name: "file"; size: 20; anchors.horizontalCenter: parent.horizontalCenter }
                                Text { width: 56; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle; text: modelData.name; color: Theme.text2; font.pixelSize: 9; font.family: Theme.font } }
                            Rectangle { anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 3; width: 18; height: 18; radius: 9; color: xm.containsMouse ? Theme.error : "#B0000000"
                                Icon { anchors.centerIn: parent; name: "close"; size: 9; stroke: 2.4; color: "white" }
                                MouseArea { id: xm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                            onClicked: { var k = index; d.files = d.files.filter(function (f, i) { return i !== k }) } } } }
                    }
                    DashedBox { width: 62; height: 62; r: 6; color: am.containsMouse || dz.containsDrag ? Theme.accent : Theme.dashed
                        Icon { anchors.centerIn: parent; name: "plus"; size: 18; stroke: 2; color: am.containsMouse ? Theme.text : Theme.text2 }
                        MouseArea { id: am; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: fd.open() }
                        Tip { text: backend.s.post_files; shown: am.containsMouse }
                        DropArea { id: dz; anchors.fill: parent; onDropped: (e) => { if (e.hasUrls) d.addFiles(e.urls) } } }
                }
            }
            // ── when
            ColumnLayout {
                Layout.fillWidth: true; Layout.alignment: Qt.AlignTop; spacing: 8
                RowLayout { Layout.fillWidth: true; spacing: 2
                    Cap { text: backend.s.post_when; Layout.fillWidth: true }
                    IconBtn { icon: "left"; size: 24; iconSize: 12; onClicked: d.month = new Date(d.month.getFullYear(), d.month.getMonth() - 1, 1) }
                    Text { Layout.preferredWidth: 112; horizontalAlignment: Text.AlignHCenter; text: backend.s.months.split(",")[d.month.getMonth()] + " " + d.month.getFullYear()
                           color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
                    IconBtn { icon: "right"; size: 24; iconSize: 12; onClicked: d.month = new Date(d.month.getFullYear(), d.month.getMonth() + 1, 1) } }
                Grid {
                    id: grid
                    Layout.fillWidth: true
                    columns: 7
                    readonly property real cw: Math.floor(width / 7)
                    readonly property string todayIso: d.opened ? d.iso(new Date()) : ""
                    readonly property var cells: {
                        var out = [], st = new Date(d.month); st.setDate(1 - ((st.getDay() + 6) % 7))
                        for (var i = 0; i < 42; ++i) out.push(new Date(st.getFullYear(), st.getMonth(), st.getDate() + i))
                        return out
                    }
                    Repeater { model: backend.s.wd_short.split(",")
                        Text { width: grid.cw; height: 20; horizontalAlignment: Text.AlignHCenter; text: modelData; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
                    Repeater { model: grid.cells
                        Item { id: ce
                            readonly property string key: d.iso(modelData)
                            readonly property bool past: key < grid.todayIso
                            readonly property bool on: key === d.day
                            objectName: "postDay" + key
                            width: grid.cw; height: 30
                            opacity: modelData.getMonth() === d.month.getMonth() ? 1 : 0.45
                            Rectangle { anchors.fill: parent; anchors.margins: 1.5; radius: 6; color: ce.on ? Theme.accent : dm.containsMouse && !ce.past ? Theme.hover : "transparent" }
                            // today: a square frame around a bold number, as in the calendars
                            Rectangle { visible: ce.key === grid.todayIso; anchors.centerIn: parent; width: 24; height: 20; radius: 3; color: "transparent"
                                        border.color: ce.on ? "white" : Theme.text; border.width: 1.5 }
                            Text { anchors.centerIn: parent; text: modelData.getDate(); color: ce.on ? "white" : ce.past ? Theme.text3 : Theme.text
                                   font.pixelSize: Theme.fs; font.family: Theme.font; font.bold: ce.key === grid.todayIso }
                            MouseArea { id: dm; anchors.fill: parent; hoverEnabled: true; enabled: !ce.past; cursorShape: Qt.PointingHandCursor
                                        onClicked: { d.day = ce.key; d.problem = "" } } } }
                }
                RowLayout { spacing: 8; Layout.topMargin: 4
                    TimeField { id: tm; objectName: "postTime"; implicitWidth: 74; implicitHeight: 32; font.pixelSize: 15; value: d.time; onCommitted: (v) => { d.time = v; d.problem = "" } }
                    Btn { implicitHeight: 28; text: backend.s.post_in_30; onClicked: d.inMinutes(30) }
                    Btn { implicitHeight: 28; text: backend.s.post_in_60; onClicked: d.inMinutes(60) } }
            }
        }
        RowLayout {
            Layout.fillWidth: true; Layout.leftMargin: 20; Layout.rightMargin: 20; Layout.bottomMargin: 16; Layout.topMargin: 4; spacing: 8
            Item { Layout.fillWidth: true; implicitHeight: warnT.implicitHeight
                Text { id: warnT; objectName: "postProblem"; width: parent.width; wrapMode: Text.WordWrap
                       // a day off chosen by hand is the user's decision: only a reminder
                       readonly property bool dayOff: (backend.settings.blackoutDays || []).indexOf(d.day) >= 0
                       text: d.problem !== "" ? d.problem : dayOff ? backend.s.post_day_off : ""; color: d.problem !== "" ? Theme.errorText : Theme.warn; font.pixelSize: Theme.fs; font.family: Theme.font } }
            Btn { text: backend.s.cancel; implicitHeight: 32; onClicked: d.close() }
            Btn { objectName: "postSave"; kind: "primary"; implicitHeight: 32; icon: "check"; text: d.runId ? backend.s.save : backend.s.post_add; onClicked: d.save() }
        }
    }
}
