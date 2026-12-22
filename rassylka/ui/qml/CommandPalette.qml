import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Ctrl+K: search channels (open their tab) and menu commands.
Popup {
    id: p
    property var commands: []        // [{title, run}]
    property string q: ""
    property int cur: 0
    parent: Overlay.overlay
    x: (parent.width - width) / 2; y: 34 * Theme.zoom
    scale: Theme.zoom; transformOrigin: Popup.Top
    width: 480; padding: 6
    modal: true; focus: true
    Overlay.modal: Rectangle { color: "#40000000" }
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    background: Rectangle { color: Theme.panel; radius: Theme.radius; border.color: Theme.borderStrong }
    onOpened: { field.text = ""; q = ""; cur = 0; field.forceActiveFocus() }

    readonly property var results: {
        if (!visible) return []          // closed: nothing to build on every change of the journal
        var out = [], s = q.trim().toLowerCase()
        var chs = backend.journalChannels.slice(1)
        for (var i = 0; i < chs.length; ++i)
            if (!s || chs[i].title.toLowerCase().indexOf(s) >= 0)
                out.push({ group: backend.s.palette_channels, title: chs[i].title, cid: chs[i].id })
        for (var j = 0; j < commands.length; ++j)
            if (commands[j].enabled !== false && (!s || commands[j].title.toLowerCase().indexOf(s) >= 0))
                out.push({ group: backend.s.palette_commands, title: commands[j].title, cmd: j })
        return out
    }
    function run(i) {
        var r = results[i]
        if (!r) return
        close()
        if (r.cid !== undefined) backend.openChannel(r.cid)
        else commands[r.cmd].run()
    }

    contentItem: ColumnLayout {
        spacing: 4
        Field {
            id: field
            Layout.fillWidth: true
            icon: "search"; placeholderText: backend.s.cmd_search_ph
            onTextChanged: { p.q = text; p.cur = 0 }
            Keys.onDownPressed: p.cur = Math.min(p.results.length - 1, p.cur + 1)
            Keys.onUpPressed: p.cur = Math.max(0, p.cur - 1)
            onAccepted: p.run(p.cur)
        }
        ListView {
            id: lv
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, 360)
            clip: true
            model: p.results
            currentIndex: p.cur
            section.property: "group"
            section.delegate: Text { width: lv.width; height: 22; leftPadding: 8; verticalAlignment: Text.AlignVCenter
                                     text: section; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            delegate: Rectangle {
                width: lv.width; height: 24; radius: Theme.radiusSmall
                color: index === p.cur ? Theme.accentSoft : (rm.containsMouse ? Theme.hover : "transparent")
                Text { x: 10; anchors.verticalCenter: parent.verticalCenter; text: modelData.title; color: index === p.cur ? Theme.selText : Theme.text
                       font.pixelSize: Theme.fs; font.family: Theme.font }
                MouseArea { id: rm; anchors.fill: parent; hoverEnabled: true; onClicked: p.run(index) }
            }
        }
        Text { visible: p.results.length === 0; text: backend.s.add_empty; color: Theme.text2; leftPadding: 8
               font.pixelSize: Theme.fs; font.family: Theme.font; Layout.bottomMargin: 4 }
    }
}
