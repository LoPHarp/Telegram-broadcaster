import QtQuick
import QtQuick.Layouts

ModalPopup {
    id: c
    property string message: ""
    property string confirmText: ""
    property bool showChecks: false
    property bool checkText: true
    property bool checkAtts: true
    property bool danger: false
    property bool infoOnly: false
    property var onConfirm: null
    width: 440

    function ask(msg, okText, cb, opts) {
        message = msg; confirmText = okText; onConfirm = cb
        showChecks = !!(opts && opts.checks); danger = !!(opts && opts.danger); infoOnly = !!(opts && opts.info)
        checkText = true; checkAtts = true
        open()
    }
    contentItem: ColumnLayout {
        spacing: 14
        Text { Layout.fillWidth: true; Layout.leftMargin: 18; Layout.rightMargin: 18; Layout.topMargin: 18
               text: c.message; wrapMode: Text.WordWrap; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font
               lineHeight: 1.2 }
        RowLayout {
            visible: c.showChecks; Layout.leftMargin: 18; spacing: 18
            CheckBoxX { text: backend.s.apply_all_text; checked: c.checkText; onToggled: (v) => c.checkText = v }
            CheckBoxX { text: backend.s.apply_all_atts; checked: c.checkAtts; onToggled: (v) => c.checkAtts = v }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.lineInner }
        RowLayout {
            Layout.fillWidth: true; Layout.rightMargin: 12; Layout.bottomMargin: 12; spacing: 8
            Item { Layout.fillWidth: true }
            Btn { visible: !c.infoOnly; text: backend.s.cancel; onClicked: c.close() }
            Btn {
                kind: c.danger ? "danger" : "primary"
                text: c.infoOnly ? backend.s.ok : c.confirmText
                enabled: !c.showChecks || c.checkText || c.checkAtts
                onClicked: { var cb = c.onConfirm; c.close(); if (cb && !c.infoOnly) cb(c.checkText, c.checkAtts) }
            }
        }
    }
}
