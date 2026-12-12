import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Подстановка»: one input row per option → «{а|б|в}» inserted into the text (or an existing group edited).
ModalPopup {
    id: d
    width: 460
    signal done(int start, int end, string text)
    property int start: 0
    property int end: 0
    property bool editing: false
    property var opts: ["", ""]
    property string err: ""

    // text: editor text, pos: cursor, selStart/selEnd: selection
    function ask(text, pos, selStart, selEnd) {
        var g = backend.spinGroupAt(text, pos)
        if (g.options !== undefined) {
            editing = true; start = g.start; end = g.end; opts = g.options.slice()
        } else {
            editing = false; start = selStart; end = selEnd
            opts = selEnd > selStart ? [text.slice(selStart, selEnd), ""] : ["", ""]
        }
        err = ""
        open()
        Qt.callLater(function () { var r = rows.itemAt(opts[0] === "" ? 0 : 1); if (r) r.field.forceActiveFocus() })
    }
    function cleaned() { return opts.filter(function (o) { return o.trim() !== "" }) }
    function accept() {
        var c = cleaned()
        if (c.length < 2) { err = backend.s.spin_need_two; return }
        d.done(start, end, "{" + c.join("|") + "}")
        close()
    }
    function setOpt(i, v) { var o = opts.slice(); o[i] = v; opts = o; err = "" }
    function addRow() {
        opts = opts.concat([""])
        Qt.callLater(function () { var r = rows.itemAt(opts.length - 1); if (r) r.field.forceActiveFocus() })
    }
    function removeRow(i) { var o = opts.slice(); o.splice(i, 1); opts = o }

    contentItem: ColumnLayout {
        spacing: 0
        RowLayout {
            Layout.fillWidth: true; Layout.margins: 14; Layout.bottomMargin: 10
            Text { text: "{ | }"; color: Theme.warn; font.pixelSize: 14; font.bold: true; font.family: Theme.mono }
            Text { text: backend.s.spin_title; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold
                   font.family: Theme.font; Layout.fillWidth: true; Layout.leftMargin: 6 }
            IconBtn { icon: "close"; size: 24; iconSize: 12; onClicked: d.close() }
        }
        Text { Layout.fillWidth: true; Layout.leftMargin: 14; Layout.rightMargin: 14; text: backend.s.spin_hint
               wrapMode: Text.WordWrap; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font; lineHeight: 1.15 }
        ColumnLayout {
            Layout.fillWidth: true; Layout.margins: 14; Layout.topMargin: 12
            spacing: 6
            Repeater {
                id: rows
                model: d.opts.length
                RowLayout {
                    property alias field: f
                    Layout.fillWidth: true; spacing: 6
                    Text { text: (index + 1) + "."; color: Theme.text3; font.pixelSize: Theme.fs; font.family: Theme.mono
                           Layout.preferredWidth: 20; horizontalAlignment: Text.AlignRight }
                    Field {
                        id: f; Layout.fillWidth: true; implicitHeight: 30
                        placeholderText: Theme.tr("spin_row_ph", [index + 1])
                        text: d.opts[index] || ""
                        onTextEdited: d.setOpt(index, text)
                        onAccepted: index === d.opts.length - 1 && text.trim() !== "" ? d.addRow() : d.accept()
                    }
                    IconBtn { icon: "trash"; size: 26; iconSize: 12; tip: backend.s.remove
                              opacity: d.opts.length > 2 ? 1 : 0.3; enabled: d.opts.length > 2; onClicked: d.removeRow(index) }
                }
            }
            Btn { Layout.leftMargin: 26; kind: "ghost"; icon: "plus"; text: backend.s.spin_add_row; onClicked: d.addRow() }
        }
        Rectangle {
            Layout.fillWidth: true; Layout.leftMargin: 14; Layout.rightMargin: 14
            implicitHeight: res.implicitHeight + 16; radius: Theme.radius; color: Theme.bg; border.color: Theme.border
            Column {
                id: res; x: 10; y: 8; width: parent.width - 20; spacing: 4
                Text { text: backend.s.spin_result; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                Text { width: parent.width; wrapMode: Text.WrapAnywhere; color: Theme.warn; font.pixelSize: Theme.fs; font.family: Theme.mono
                       text: "{" + (d.cleaned().length ? d.cleaned().join("|") : "…|…") + "}" }
            }
        }
        Text { Layout.fillWidth: true; Layout.margins: 14; Layout.bottomMargin: 0; text: backend.s.spin_edit_hint
               wrapMode: Text.WordWrap; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
        Text { visible: d.err !== ""; Layout.leftMargin: 14; Layout.topMargin: 8; text: d.err; color: Theme.errorText
               font.pixelSize: Theme.fsSmall; font.family: Theme.font }
        RowLayout {
            Layout.fillWidth: true; Layout.margins: 14; spacing: 8
            Item { Layout.fillWidth: true }
            Btn { text: backend.s.cancel; onClicked: d.close() }
            Btn { kind: "primary"; text: d.editing ? backend.s.spin_save : backend.s.spin_insert; onClicked: d.accept() }
        }
    }
}
