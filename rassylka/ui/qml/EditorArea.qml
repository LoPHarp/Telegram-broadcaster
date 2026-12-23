import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Step «Объявление»: variants (sheets) → pictures of the variant → text with formatting.
Item {
    id: root
    signal revertRequested()
    signal removeVariantRequested(int idx)
    signal templatesRequested()
    readonly property var ed: backend.editor
    readonly property bool detailed: backend.mode === "detailed"
    readonly property bool canRevert: detailed && ed.canRevert === true
    readonly property bool textShared: (ed.textFrom === undefined ? -1 : ed.textFrom) !== -1
    readonly property bool mediaShared: (ed.mediaFrom === undefined ? -1 : ed.mediaFrom) !== -1
    readonly property bool showSources: (ed.variants || 1) > 1 || ed.isChannel === true
    property bool resetting: false
    property alias textArea: ta
    property alias spinDialog: spinDlg

    function reload() {
        resetting = true
        var pos = ta.cursorPosition
        ta.text = ed.text || ""
        ta.cursorPosition = Math.min(pos, ta.length)
        resetting = false
    }
    Connections {
        target: backend
        function onEditorReset() { root.reload() }
        function onEditorChanged() { if (!ta.activeFocus && ta.text !== (root.ed.text || "")) root.reload() }
    }
    Component.onCompleted: { reload(); backend.attachHighlighter(ta.textDocument) }

    // Bold / italic work as a switch: already marked text gets its marks removed —
    // whether the marks are inside the selection («**слово**») or right around it (a double-clicked word).
    function wrap(l, r) {
        if (root.textShared) return
        var s = ta.selectionStart, e = ta.selectionEnd
        var sel = ta.selectedText
        var t = ta.text
        if (sel.length >= l.length + r.length && sel.startsWith(l) && sel.endsWith(r)) {
            var inner = sel.slice(l.length, sel.length - r.length)
            ta.remove(s, e)
            ta.insert(s, inner)
            ta.select(s, s + inner.length)
            ta.forceActiveFocus()
            return
        }
        if (s >= l.length && t.slice(s - l.length, s) === l && t.slice(e, e + r.length) === r) {
            ta.remove(e, e + r.length)
            ta.remove(s - l.length, s)
            ta.select(s - l.length, e - l.length)
            ta.forceActiveFocus()
            return
        }
        ta.remove(s, e)
        ta.insert(s, l + sel + r)
        if (sel.length === 0) ta.cursorPosition = s + l.length
        else ta.select(s, s + l.length + sel.length + r.length)
        ta.forceActiveFocus()
    }
    function openSpin() { if (!root.textShared) spinDlg.ask(ta.text, ta.cursorPosition, ta.selectionStart, ta.selectionEnd) }
    function replaceRange(s, e, str) {
        if (root.textShared) return
        ta.remove(s, e)
        ta.insert(s, str)
        ta.cursorPosition = s + str.length
        ta.forceActiveFocus()
    }
    function format(kind) {
        if (root.textShared) return
        if (kind === "bold") wrap("**", "**")
        else if (kind === "italic") wrap("__", "__")
        else if (kind === "spin") openSpin()
        else linkPop.open()
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        // ── 1. variants of the announcement, like sheets in Excel
        Rectangle {
            id: sheets
            Layout.fillWidth: true; Layout.preferredHeight: 38
            color: Theme.panelHeader
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.borderStrong }
            Row {
                id: sheetRow
                x: 8; height: parent.height
                spacing: 2
                Text { text: backend.s.variants_title; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                       anchors.verticalCenter: parent.verticalCenter; rightPadding: 8; visible: sheets.width > 520 }
                Repeater {
                    model: root.ed.variants || 1
                    Rectangle {
                        id: sheet
                        readonly property bool cur: index === root.ed.variant
                        readonly property bool canRemove: (root.ed.variants || 1) > 1
                        property bool renaming: false
                        readonly property string label: ((root.ed.variantNames || [])[index]) || Theme.tr("variant_n", [index + 1])
                        function startRename() { sheet.renaming = true; ren.text = ((root.ed.variantNames || [])[index]) || ""
                                                 ren.forceActiveFocus() }
                        function finishRename(save) {
                            if (!sheet.renaming) return
                            sheet.renaming = false
                            if (save) backend.renameVariant(index, ren.text)
                        }
                        y: 4; width: Math.max(sl.implicitWidth, sheet.renaming ? 120 : 0) + (canRemove ? 66 : 52); height: parent.height - 4
                        color: cur ? Theme.panel : (sh.hovered ? Theme.hover : "transparent")
                        border.color: cur ? Theme.borderStrong : "transparent"
                        // the current sheet merges into the block below
                        Rectangle { visible: sheet.cur; anchors.bottom: parent.bottom; x: 1; width: parent.width - 2; height: 2; color: Theme.panel }
                        Rectangle { visible: sheet.cur; width: parent.width; height: 2; color: Theme.accent }
                        HoverHandler { id: sh }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                                    onClicked: (m) => m.button === Qt.MiddleButton && sheet.canRemove ? root.removeVariantRequested(index)
                                                                                                   : backend.setVariant(index)
                                    onDoubleClicked: (m) => { if (m.button === Qt.LeftButton) sheet.startRename() } }
                        Text { id: sl; x: 16; anchors.verticalCenter: parent.verticalCenter; visible: !sheet.renaming
                               text: sheet.label; color: sheet.cur ? Theme.text : Theme.text2; elide: Text.ElideRight
                               width: Math.min(implicitWidth, 220)
                               font.pixelSize: Theme.fs; font.family: Theme.font; font.weight: sheet.cur ? Font.DemiBold : Font.Normal }
                        // renaming in place: Enter saves, Esc cancels, an empty name brings back «Вариант N»
                        Rectangle {
                            visible: sheet.renaming
                            x: 10; width: parent.width - (sheet.canRemove ? 52 : 38); height: 22; anchors.verticalCenter: parent.verticalCenter
                            color: Theme.bg; border.color: Theme.accent; radius: Theme.radius
                            TextInput {
                                id: ren
                                anchors.fill: parent; anchors.leftMargin: 6; anchors.rightMargin: 6; verticalAlignment: TextInput.AlignVCenter
                                color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; maximumLength: 40; clip: true
                                selectByMouse: true; selectionColor: Theme.accentSoft; selectedTextColor: Theme.selText
                                onAccepted: sheet.finishRename(true)
                                Keys.onEscapePressed: sheet.finishRename(false)
                                onActiveFocusChanged: if (!activeFocus) sheet.finishRename(true)
                                Text { visible: ren.text === ""; anchors.fill: parent; verticalAlignment: Text.AlignVCenter
                                       text: Theme.tr("variant_n", [index + 1]); color: Theme.text3; font: ren.font }
                            }
                        }
                        IconBtn { visible: !sheet.renaming && (sheet.cur || sh.hovered)
                                  anchors.right: parent.right; anchors.rightMargin: sheet.canRemove ? 26 : 6; anchors.verticalCenter: parent.verticalCenter
                                  icon: "pencil"; size: 20; iconSize: 11; tip: backend.s.variant_rename
                                  onClicked: sheet.startRename() }
                        IconBtn { visible: sheet.canRemove && !sheet.renaming && (sheet.cur || sh.hovered)
                                  anchors.right: parent.right; anchors.rightMargin: 4; anchors.verticalCenter: parent.verticalCenter
                                  icon: "close"; size: 20; iconSize: 10; tip: backend.s.variant_remove
                                  onClicked: root.removeVariantRequested(index) }
                    }
                }
                Rectangle {
                    y: 4; width: al.implicitWidth + 24; height: parent.height - 4
                    color: am.containsMouse ? Theme.hover : "transparent"
                    Row { id: al; anchors.centerIn: parent; spacing: 6
                          Icon { name: "plus"; size: 13; stroke: 2.2; color: Theme.textMenu; anchors.verticalCenter: parent.verticalCenter }
                          Text { visible: sheets.width > 140 + 110 * (root.ed.variants || 1); text: backend.s.variant_add_tab; color: Theme.textMenu
                                 font.pixelSize: Theme.fs; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter } }
                    MouseArea { id: am; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: addMenu.popup(0, parent.height) }
                    // what the new variant starts from: empty, a copy, or (in a chat) a general variant
                    MenuX {
                        id: addMenu; objectName: "addMenu"; implicitWidth: 220
                        Instantiator {
                            model: root.ed.addOptions || []
                            delegate: MenuItemX { text: modelData.label; onTriggered: backend.addVariantFrom(modelData.key) }
                            onObjectAdded: (i, o) => addMenu.insertItem(i, o)
                            onObjectRemoved: (i, o) => addMenu.removeItem(o)
                        }
                    }
                    Tip { text: backend.s.variant_add; shown: am.containsMouse }
                }
                Item { width: 6; height: 1 }
                InfoTip { size: 14; text: backend.s.variants_i; anchors.verticalCenter: parent.verticalCenter }
            }
            // saved announcements: save this variant / put a saved one here
            // (text only when it fits next to the sheets, the icon alone otherwise; also in «Правка» and Ctrl+K)
            Btn {
                id: tplBtn
                readonly property real room: sheets.width - sheetRow.x - sheetRow.width - 16
                anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
                kind: "ghost"; icon: "bookmark"
                compact: room < tplText.implicitWidth + 50
                text: compact ? "" : backend.s.tpl_btn
                visible: room > 34
                tip: backend.s.tpl_btn_i
                onClicked: root.templatesRequested()
                Text { id: tplText; visible: false; text: backend.s.tpl_btn; font.pixelSize: Theme.fs; font.family: Theme.font }
            }
        }
        // ── 2. pictures of this variant: own or «as in variant N»
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: 36
            color: Theme.panel
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12
                spacing: 8
                Text { text: backend.s.media_title; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
                ComboX {
                    visible: root.showSources
                    Layout.fillWidth: true; Layout.maximumWidth: 260; Layout.minimumWidth: 90
                    textRole: "label"
                    model: root.ed.mediaOptions || []
                    currentIndex: {
                        var o = root.ed.mediaOptions || []
                        for (var i = 0; i < o.length; ++i) if (o[i].key === root.ed.mediaFrom) return i
                        return 0
                    }
                    onActivated: (i) => backend.setMediaFrom(root.ed.mediaOptions[i].key)
                }
                InfoTip { size: 14; text: backend.s.media_i }
                Item { Layout.fillWidth: true }
            }
        }
        CopiedBar { what: "media"; on: (root.ed.copiedMedia || "") !== ""; text: backend.s.copied_media }
        AttachmentStrip { Layout.fillWidth: true; Layout.preferredHeight: 88; readOnly: root.mediaShared }
        Rectangle {
            visible: root.mediaShared && (root.ed.mediaHint || "") !== ""
            Layout.fillWidth: true; Layout.preferredHeight: mh.implicitHeight + 10
            color: Theme.panel
            Text { id: mh; x: 12; width: parent.width - 24; anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap
                   text: root.ed.mediaHint || ""; color: Theme.text2
                   font.pixelSize: Theme.fsSmall; font.family: Theme.font }
        }
        // how the pictures go: all or some at random, with the text as their caption or apart
        // (two rows when the editor is narrow, so that nothing runs over the edge)
        Rectangle {
            objectName: "sendOptions"
            visible: (root.ed.atts || []).length > 0
            Layout.fillWidth: true; Layout.preferredHeight: how.implicitHeight + 12
            color: Theme.panel
            GridLayout {
                id: how
                readonly property bool canPick: (root.ed.mediaCount || 0) > 1
                x: 12; y: 4; width: parent.width - 24
                columns: canPick && root.width < 575 ? 1 : 2; rowSpacing: 6; columnSpacing: 20
                RowLayout {
                    visible: how.canPick; spacing: 8; Layout.fillWidth: how.columns === 1
                    Text { text: backend.s.pick_label; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
                    ComboX {
                        objectName: "pickBox"
                        Layout.preferredWidth: 190; Layout.maximumWidth: 190; Layout.fillWidth: true
                        enabled: !root.mediaShared; opacity: enabled ? 1 : 0.6
                        textRole: "label"
                        model: root.ed.pickOptions || []
                        currentIndex: Math.max(0, root.ed.pick || 0)
                        onActivated: (i) => backend.setPick(root.ed.pickOptions[i].key)
                    }
                    InfoTip { size: 14; text: backend.s.pick_i }
                }
                RowLayout {
                    spacing: 8; Layout.fillWidth: true
                    CheckBoxX { text: backend.s.caption_mode; fontSize: Theme.fs; textColor: Theme.text
                                Layout.preferredWidth: Math.min(implicitWidth, how.width - 30)
                                checked: root.ed.caption === true; onToggled: (v) => backend.setCaptionMode(v) }
                    InfoTip { size: 14; text: Theme.tr("caption_i", [root.ed.captionLimit]) }
                    Item { Layout.fillWidth: true }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.borderStrong }
        // ── 3. text: formatting (left, large), then the text itself
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: 40
            color: Theme.panelHeader
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.lineInner }
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 8
                spacing: 4
                FmtBtn { label: "B"; bold: true; tip: backend.s.fmt_bold + "  (Ctrl+B)"; onClicked: root.wrap("**", "**") }
                FmtBtn { label: "I"; italic: true; tip: backend.s.fmt_italic + "  (Ctrl+I)"; onClicked: root.wrap("__", "__") }
                FmtBtn { label: "{ | }"; mono: true; labelColor: Theme.warn; extra: root.width > 400 ? backend.s.spin_btn : ""
                         tip: backend.s.fmt_spin; onClicked: root.openSpin() }
                FmtBtn { iconName: "link"; tip: backend.s.fmt_link; onClicked: if (!root.textShared) linkPop.open() }
                Item { Layout.fillWidth: true }
                // where the text of this variant comes from
                Text { visible: root.showSources; text: backend.s.text_src_title; color: Theme.text
                       font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
                ComboX {
                    visible: root.showSources
                    implicitWidth: Math.min(230, Math.max(150, root.width * 0.3))
                    textRole: "label"
                    model: root.ed.textOptions || []
                    currentIndex: {
                        var o = root.ed.textOptions || []
                        for (var i = 0; i < o.length; ++i) if (o[i].key === root.ed.textFrom) return i
                        return 0
                    }
                    onActivated: (i) => backend.setTextFrom(root.ed.textOptions[i].key)
                }
                InfoTip { visible: root.showSources; size: 14; text: backend.s.text_src_i }
            }
        }
        Rectangle {
            visible: root.textShared && (root.ed.textHint || "") !== ""
            Layout.fillWidth: true; Layout.preferredHeight: th.implicitHeight + 10
            color: Theme.panel
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.lineInner }
            Text { id: th; x: 12; width: parent.width - 24; anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap
                   text: root.ed.textHint || ""; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
        }
        CopiedBar { what: "text"; on: (root.ed.copiedText || "") !== ""; text: backend.s.copied_text }
        // editor with line numbers
        Item {
            Layout.fillWidth: true; Layout.fillHeight: true
            clip: true
            Rectangle { anchors.fill: parent; color: Theme.bg }
            Item {
                id: gutter
                width: 38; height: parent.height
                Repeater {
                    model: gutter.lines
                    Text {
                        x: 0; width: 28; horizontalAlignment: Text.AlignRight
                        y: modelData.y - sv.contentItem.contentY
                        height: modelData.h; verticalAlignment: Text.AlignVCenter
                        text: index + 1; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.mono
                    }
                }
                property var lines: []
                function recalc() {
                    var out = [], pos = 0, parts = ta.text.split("\n")
                    for (var i = 0; i < parts.length; ++i) {
                        var r = ta.positionToRectangle(pos)
                        out.push({ y: r.y + ta.y, h: r.height })
                        pos += parts[i].length + 1
                    }
                    lines = out
                }
                Timer { id: gutterTimer; interval: 0; onTriggered: gutter.recalc() }
            }
            ScrollView {
                id: sv
                anchors.fill: parent; anchors.leftMargin: 38
                clip: true
                TextArea {
                    id: ta
                    wrapMode: TextEdit.Wrap
                    color: Theme.text; font.pixelSize: Theme.fsText; font.family: Theme.font
                    placeholderText: backend.s.text_ph; placeholderTextColor: Theme.text3
                    selectByMouse: true; selectionColor: Theme.accent
                    readOnly: root.textShared
                    opacity: root.textShared ? 0.75 : 1
                    background: null
                    leftPadding: 8; rightPadding: 14; topPadding: 10; bottomPadding: 10
                    onTextChanged: { if (!root.resetting) backend.editText(text); gutterTimer.restart() }
                    onWidthChanged: gutterTimer.restart()
                    onContentHeightChanged: gutterTimer.restart()
                }
            }
        }
        // counter
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: 28
            color: Theme.panel
            Rectangle { width: parent.width; height: 1; color: Theme.lineInner }
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12
                spacing: 8
                Item { Layout.fillWidth: true }
                Text { visible: root.ed.tooLong === true; text: backend.s.too_long; color: Theme.errorText; elide: Text.ElideRight
                       font.pixelSize: Theme.fsSmall; font.family: Theme.font; Layout.maximumWidth: root.width * 0.6 }
                Text { text: (root.ed.spin ? Theme.tr("count_upto", [root.ed.count || 0]) : (root.ed.count || 0)) + " / " + (root.ed.limit || 0)
                       color: root.ed.tooLong ? Theme.errorText : Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
            }
        }
    }

    SpinDialog { id: spinDlg; onDone: (s, e, t) => root.replaceRange(s, e, t) }

    // «own» after «as in the general variant» starts from a copy: say so, and one click starts from empty
    component CopiedBar: Rectangle {
        id: cb
        property string what: ""
        property bool on: false
        property string text: ""
        objectName: "copied_" + what
        visible: on
        Layout.fillWidth: true; Layout.preferredHeight: cbRow.implicitHeight + 12
        color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.14)
        Rectangle { width: 3; height: parent.height; color: Theme.accent }
        RowLayout {
            id: cbRow
            x: 12; width: parent.width - 20; anchors.verticalCenter: parent.verticalCenter; spacing: 8
            Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: cb.text; color: Theme.text
                   font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            Btn { text: backend.s.copied_clear; icon: "trash"; onClicked: backend.clearCopied(cb.what) }
            Btn { text: backend.s.copied_keep; kind: "ghost"; onClicked: backend.keepCopied(cb.what) }
        }
    }
    component FmtBtn: Rectangle {
        id: fb
        property string label: ""
        property string extra: ""
        property string iconName: ""
        property bool bold: false
        property bool italic: false
        property bool mono: false
        property color labelColor: Theme.text
        property string tip: ""
        signal clicked()
        implicitWidth: Math.max(32, fr.implicitWidth + 18); implicitHeight: 30
        radius: Theme.radius
        color: fm.pressed ? Theme.accentSoft : (fm.containsMouse ? Theme.hover : Theme.panel)
        border.color: fm.containsMouse ? Theme.borderStrong : Theme.border
        Row {
            id: fr; anchors.centerIn: parent; spacing: 6
            Icon { visible: fb.iconName !== ""; name: fb.iconName || "link"; size: 15; stroke: 2; color: Theme.text
                   anchors.verticalCenter: parent.verticalCenter }
            Text { visible: fb.label !== ""; text: fb.label; color: fb.labelColor; font.pixelSize: 15
                   font.family: fb.mono ? Theme.mono : Theme.font; font.bold: fb.bold || fb.mono; font.italic: fb.italic
                   anchors.verticalCenter: parent.verticalCenter }
            Text { visible: fb.extra !== ""; text: fb.extra; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font
                   anchors.verticalCenter: parent.verticalCenter }
        }
        MouseArea { id: fm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: fb.clicked() }
        Tip { text: fb.tip; shown: fm.containsMouse }
    }

    // шаблон, брошенный на блок варианта (текст, картинки, вкладки), встаёт в открытый вариант
    DropArea {
        id: tplDrop
        anchors.fill: parent; z: 20
        keys: ["tpl"]
        property string tplName: containsDrag && drag.source ? (drag.source.tplName || "") : ""
        onDropped: (d) => {
            var id = d.source ? d.source.tplId : undefined
            if (id !== undefined && id >= 0) { backend.applyTemplate(id, false); d.acceptProposedAction() }
        }
        Rectangle {
            anchors.fill: parent; visible: tplDrop.containsDrag
            color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.18)
            border.color: Theme.accent; border.width: 2; radius: Theme.radius
            Rectangle {
                anchors.centerIn: parent; width: Math.min(parent.width - 40, dropT.implicitWidth + 40); height: 44
                radius: Theme.radius; color: Theme.panelHeader; border.color: Theme.accent
                Text { id: dropT; anchors.centerIn: parent; width: parent.width - 20; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
                       text: backend.s.tpl_drop_here
                       color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
            }
        }
    }
    Popup {
        id: linkPop
        x: 8; y: 42; width: 300; padding: 8
        scale: Theme.zoom; transformOrigin: Popup.TopLeft
        background: Rectangle { color: Theme.panel; radius: Theme.radius; border.color: Theme.borderStrong }
        onOpened: { urlField.text = ""; urlField.forceActiveFocus() }
        contentItem: RowLayout {
            spacing: 6
            Field { id: urlField; Layout.fillWidth: true; placeholderText: backend.s.link_url_ph; onAccepted: okBtn.clicked() }
            Btn { id: okBtn; kind: "primary"; text: "OK"
                  onClicked: { if (urlField.text.trim()) root.wrap("[", "](" + urlField.text.trim() + ")"); linkPop.close() } }
        }
    }
}
