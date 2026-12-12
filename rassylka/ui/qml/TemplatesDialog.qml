import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Шаблоны объявлений»: save the variant open now (text + files) under a name, put a saved one into this variant
// or into a new variant. Replace / delete ask right in the row, rename edits the name in place.
ModalPopup {
    id: d
    width: 640
    height: Math.min(620, (parent ? parent.height : 700) - 60, implicitHeight)
    property var draft: ({})
    property string filter: ""
    property int busyRow: -1          // a row asking «replace?» / «delete?» or being renamed
    property string busyKind: ""      // replace | delete | rename
    readonly property var shown: {
        var f = filter.trim().toLowerCase(), out = []
        for (var i = 0; i < backend.templates.length; ++i) {
            var t = backend.templates[i]
            if (!f || t.name.toLowerCase().indexOf(f) >= 0 || t.preview.toLowerCase().indexOf(f) >= 0) out.push(t)
        }
        return out
    }
    // (backend.templates in the binding: re-check when the list changes)
    readonly property bool nameTaken: nameField.text.trim() !== "" && backend.templates.length >= 0
                                      && backend.templateExists(nameField.text)

    function show(focusSave) {
        draft = backend.templateDraft()
        nameField.text = draft.name || ""
        filter = ""; busyRow = -1; busyKind = ""
        open()
        if (focusSave) Qt.callLater(function () { nameField.forceActiveFocus(); nameField.selectAll() })
    }
    function save() {
        if (draft.empty) return
        backend.saveTemplate(nameField.text)
        draft = backend.templateDraft()
        nameField.text = ""
    }
    function use(t, asNew) {
        if (!asNew && !draft.empty && !(busyRow === t.id && busyKind === "replace")) { busyRow = t.id; busyKind = "replace"; return }
        backend.applyTemplate(t.id, asNew)
        close()
    }

    contentItem: ColumnLayout {
        spacing: 0
        RowLayout {
            Layout.fillWidth: true; Layout.margins: 14; Layout.bottomMargin: 6
            Icon { name: "bookmark"; size: 16; stroke: 2; color: Theme.text }
            Text { text: backend.s.tpl_title; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold
                   font.family: Theme.font; Layout.fillWidth: true; Layout.leftMargin: 6 }
            IconBtn { icon: "close"; size: 24; iconSize: 12; onClicked: d.close() }
        }
        Text { Layout.fillWidth: true; Layout.leftMargin: 14; Layout.rightMargin: 14; text: backend.s.tpl_hint
               wrapMode: Text.WordWrap; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font; lineHeight: 1.15 }

        // ── save the variant open now
        Rectangle {
            Layout.fillWidth: true; Layout.margins: 14; Layout.bottomMargin: 8
            implicitHeight: saveCol.implicitHeight + 20
            radius: Theme.radius; color: Theme.bg; border.color: Theme.border
            ColumnLayout {
                id: saveCol
                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 10
                spacing: 6
                Text { text: (d.draft.variants || 1) > 1 ? Theme.tr("tpl_save_variant", [d.draft.variant || 1]) : backend.s.tpl_save
                       color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.Medium; font.family: Theme.font }
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    Field { id: nameField; Layout.fillWidth: true; placeholderText: backend.s.tpl_name_ph
                            enabled: !d.draft.empty; onAccepted: d.save() }
                    Btn { kind: "primary"; icon: "bookmark"; text: d.nameTaken ? backend.s.tpl_replace_btn : backend.s.tpl_save_btn
                          enabled: !d.draft.empty; onClicked: d.save() }
                }
                Text {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap
                    font.pixelSize: Theme.fsSmall; font.family: Theme.font
                    color: d.draft.empty ? Theme.warn : d.nameTaken ? Theme.warn : Theme.text2
                    text: d.draft.empty ? backend.s.tpl_empty_variant
                          : d.nameTaken ? backend.s.tpl_name_taken
                          : (d.draft.files || 0) > 0 ? Theme.tr("tpl_saves_files", [d.draft.files]) : backend.s.tpl_saves_text
                }
            }
        }

        // ── saved templates
        RowLayout {
            Layout.fillWidth: true; Layout.leftMargin: 14; Layout.rightMargin: 14; Layout.bottomMargin: 6
            visible: backend.templates.length > 0
            Text { text: backend.s.tpl_saved_title; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.Medium
                   font.family: Theme.font; Layout.fillWidth: true }
            Field { visible: backend.templates.length > 4; icon: "search"; Layout.preferredWidth: 200
                    placeholderText: backend.s.tpl_search_ph; text: d.filter; onTextEdited: d.filter = text }
        }
        Item {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.preferredHeight: Math.max(90, list.contentHeight)
            Layout.leftMargin: 14; Layout.rightMargin: 14; Layout.bottomMargin: 14
            Text {
                visible: backend.templates.length === 0
                anchors.centerIn: parent; width: parent.width - 40
                horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                text: backend.s.tpl_none; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font; lineHeight: 1.2
            }
            Text {
                visible: backend.templates.length > 0 && d.shown.length === 0
                anchors.centerIn: parent
                text: backend.s.tpl_not_found; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
            }
            ListView {
                id: list
                anchors.fill: parent
                clip: true; spacing: 6
                model: d.shown
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: list.contentHeight > list.height ? ScrollBar.AlwaysOn : ScrollBar.AsNeeded }
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    readonly property var t: modelData
                    readonly property bool busy: d.busyRow === t.id
                    width: list.width - 10
                    implicitHeight: rc.implicitHeight + 16
                    radius: Theme.radius
                    color: rh.hovered ? Theme.rowHover : Theme.bg
                    border.color: busy ? (d.busyKind === "delete" ? Theme.error : Theme.accent) : Theme.border
                    HoverHandler { id: rh }
                    RowLayout {
                        id: rc
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 8
                        spacing: 10
                        // first picture, or a sheet icon
                        Rectangle {
                            Layout.preferredWidth: 46; Layout.preferredHeight: 46; Layout.alignment: Qt.AlignTop
                            radius: 4; color: Theme.panel; border.color: Theme.border; clip: true
                            Image { anchors.fill: parent; anchors.margins: 1; visible: row.t.thumb !== ""; source: row.t.thumb
                                    fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 92; sourceSize.height: 92 }
                            Icon { visible: row.t.thumb === ""; anchors.centerIn: parent; name: "doc"; size: 18; color: Theme.text3 }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 3
                            RowLayout {
                                Layout.fillWidth: true; spacing: 8
                                Text { visible: !(row.busy && d.busyKind === "rename"); text: row.t.name; color: Theme.text
                                       font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font
                                       elide: Text.ElideRight; Layout.fillWidth: true }
                                Field {
                                    id: renameField
                                    visible: row.busy && d.busyKind === "rename"
                                    Layout.fillWidth: true
                                    onVisibleChanged: if (visible) { text = row.t.name; forceActiveFocus(); selectAll() }
                                    onAccepted: { if (backend.renameTemplate(row.t.id, text)) { d.busyRow = -1; d.busyKind = "" }
                                                  else renameErr.visible = true }
                                    onTextEdited: renameErr.visible = false
                                    Keys.onEscapePressed: { d.busyRow = -1; d.busyKind = "" }
                                }
                                Text { text: row.t.when; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                            }
                            Text { id: renameErr; visible: false; text: backend.s.tpl_name_taken_short; color: Theme.errorText
                                   font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                            Text { Layout.fillWidth: true; text: row.t.preview || backend.s.tpl_no_text; color: Theme.text2
                                   wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                                   font.pixelSize: Theme.fsSmall; font.family: Theme.font; lineHeight: 1.1 }
                            // actions / inline question
                            RowLayout {
                                Layout.fillWidth: true; Layout.topMargin: 4; spacing: 6
                                Text { visible: row.t.filesText !== "" && !row.busy; text: row.t.filesText; color: Theme.text3
                                       font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                                Text { visible: row.busy && d.busyKind !== "rename"; Layout.fillWidth: true; wrapMode: Text.WordWrap
                                       text: d.busyKind === "delete" ? Theme.tr("tpl_delete_q", [row.t.name])
                                                                     : Theme.tr("tpl_replace_q", [d.draft.variant || 1])
                                       color: d.busyKind === "delete" ? Theme.errorText : Theme.text
                                       font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                                Item { Layout.fillWidth: !row.busy || d.busyKind === "rename" }
                                // normal
                                Btn { visible: !row.busy; kind: "secondary"; text: (d.draft.variants || 1) > 1 ? Theme.tr("tpl_use_variant", [d.draft.variant || 1]) : backend.s.tpl_use
                                      tip: backend.s.tpl_use_i; onClicked: d.use(row.t, false) }
                                Btn { visible: !row.busy; kind: "ghost"; icon: "plus"; text: backend.s.tpl_use_new
                                      tip: backend.s.tpl_use_new_i; onClicked: d.use(row.t, true) }
                                IconBtn { visible: !row.busy; icon: "pencil"; size: 26; iconSize: 13; tip: backend.s.tpl_rename
                                          onClicked: { d.busyRow = row.t.id; d.busyKind = "rename" } }
                                IconBtn { visible: !row.busy; icon: "trash"; size: 26; iconSize: 13; tip: backend.s.tpl_delete
                                          onClicked: { d.busyRow = row.t.id; d.busyKind = "delete" } }
                                // asking
                                Btn { visible: row.busy && d.busyKind === "replace"; kind: "primary"; text: backend.s.tpl_replace_yes
                                      onClicked: d.use(row.t, false) }
                                Btn { visible: row.busy && d.busyKind === "delete"; kind: "danger"; text: backend.s.tpl_delete
                                      onClicked: { backend.deleteTemplate(row.t.id); d.busyRow = -1; d.busyKind = "" } }
                                Btn { visible: row.busy && d.busyKind === "rename"; kind: "primary"; text: backend.s.tpl_rename_ok
                                      onClicked: renameField.accepted() }
                                Btn { visible: row.busy; kind: "ghost"; text: backend.s.cancel
                                      onClicked: { d.busyRow = -1; d.busyKind = "" } }
                            }
                        }
                    }
                }
                add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(160) } }
                remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.d(120) } }
                displaced: Transition { NumberAnimation { property: "y"; duration: Theme.d(160); easing.type: Easing.OutCubic } }
            }
        }
    }
}
