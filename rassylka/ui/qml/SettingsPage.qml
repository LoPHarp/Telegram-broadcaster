import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

// «Настройки» tab: sections on the left, settings on the right (REDESIGN §3).
Rectangle {
    id: root
    color: Theme.bg
    readonly property var st: backend.settings
    property int section: 0
    readonly property var sections: [backend.s.sett_publishing, backend.s.active_title, backend.s.sett_blackout,
                                     backend.s.missed_title, backend.s.sett_variants, backend.s.sett_summary,
                                     backend.s.sett_backup, backend.s.sett_system, backend.s.sett_appearance]
    signal exportRequested()
    signal warnRequested(string text)
    property alias blackoutDialog: blackoutDlg
    signal importRequested()

    component Row2: RowLayout { Layout.fillWidth: true; spacing: 8 }
    component Label2: Text { color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
    component Hint: Text { Layout.fillWidth: true; color: Theme.text2; wrapMode: Text.WordWrap; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
    component Title: Text { color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold; font.family: Theme.font; Layout.bottomMargin: 4 }

    Rectangle {
        id: nav
        width: 200; height: parent.height; color: Theme.panel
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.line }
        Column {
            y: 8; width: parent.width - 1
            Repeater {
                model: root.sections
                Rectangle {
                    width: parent.width; height: Math.round(26 * Theme.grow)
                    color: root.section === index ? Theme.accentSoft : (nm.containsMouse ? Theme.hover : "transparent")
                    Text { x: 14; anchors.verticalCenter: parent.verticalCenter; text: modelData; width: parent.width - 20; elide: Text.ElideRight
                           color: root.section === index ? Theme.selText : Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
                    MouseArea { id: nm; anchors.fill: parent; hoverEnabled: true; onClicked: root.section = index }
                }
            }
        }
    }
    Flickable {
        anchors.left: nav.right; anchors.right: parent.right; anchors.top: parent.top; anchors.bottom: parent.bottom
        contentHeight: stack.implicitHeight + 40
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { width: 6 }
        StackLayout {
            id: stack
            x: 24; y: 20; width: Math.min(620, parent.width - 48)
            currentIndex: root.section
            onCurrentIndexChanged: if (Theme.anim) secFade.restart()
            NumberAnimation { id: secFade; target: stack; property: "opacity"; from: 0; to: 1; duration: Theme.d(170)
                              easing.type: Easing.OutCubic }
            // pause
            ColumnLayout {
                spacing: 10
                Title { text: backend.s.gap_title }
                Row2 {
                    Label2 { text: backend.s.gap_row }
                    Label2 { text: backend.s.from; color: Theme.text2 }
                    NumField { value: root.st.gapMin; from: 1; to: 240
                               onCommitted: (v) => {
                                   backend.setSetting("gapMin", v)
                                   // below the advised pause: allowed, but say plainly that it is at the user's own risk
                                   if (v < root.st.gapAdvised) root.warnRequested(Theme.tr("gap_low_text", [v]))
                               } }
                    Label2 { text: backend.s.to; color: Theme.text2 }
                    NumField { value: root.st.gapMax; from: 1; to: 240; onCommitted: (v) => backend.setSetting("gapMax", v) }
                    Label2 { text: backend.s.minutes; color: Theme.text2 }
                    InfoTip { text: backend.s.gap_i }
                    Item { Layout.fillWidth: true }
                }
                Hint { text: backend.s.gap_hint }
                Rectangle {
                    visible: root.st.gapMin < root.st.gapAdvised
                    Layout.fillWidth: true; implicitHeight: lowT.implicitHeight + 16
                    radius: Theme.radius; color: Qt.rgba(Theme.error.r, Theme.error.g, Theme.error.b, 0.12); border.color: Theme.errorText
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 8; spacing: 8
                        Icon { name: "warn"; size: 14; stroke: 2; color: Theme.errorText; Layout.alignment: Qt.AlignTop }
                        Text { id: lowT; Layout.fillWidth: true; wrapMode: Text.WordWrap; text: backend.s.gap_low_warn
                               color: Theme.errorText; font.pixelSize: Theme.fs; font.family: Theme.font }
                    }
                }
                Row2 {
                    Layout.topMargin: 8
                    Label2 { text: backend.s.sett_auto_disable }
                    InfoTip { text: backend.s.auto_disable_i }
                    Item { Layout.fillWidth: true }
                    Toggle { checked: root.st.autoDisable === true; onToggled: (v) => backend.setSetting("autoDisable", v) }
                }
                Row2 {
                    Layout.topMargin: 8
                    Label2 { text: backend.s.sett_daily_limit }
                    NumField { value: root.st.dailyLimit; from: 1; to: 1000; enabled: root.st.dailyLimitOn === true
                               opacity: enabled ? 1 : 0.45; onCommitted: (v) => backend.setSetting("dailyLimit", v) }
                    Label2 { text: backend.s.daily_limit_unit; color: Theme.text2; opacity: root.st.dailyLimitOn === true ? 1 : 0.45 }
                    InfoTip { text: backend.s.daily_limit_i }
                    Item { Layout.fillWidth: true }
                    Toggle { checked: root.st.dailyLimitOn === true; onToggled: (v) => backend.setSetting("dailyLimitOn", v) }
                }
                Hint { text: root.st.dailyLimitOn === true ? Theme.tr("daily_limit_today", [root.st.sentToday, root.st.dailyLimit])
                                                            : backend.s.daily_limit_off }
                Rectangle {
                    Layout.fillWidth: true; Layout.topMargin: 8; implicitHeight: lim.implicitHeight + 20
                    radius: Theme.radius; color: "transparent"; border.color: Theme.warnBorder
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 10; spacing: 8
                        Icon { name: "warn"; size: 14; stroke: 2; color: Theme.warn; Layout.alignment: Qt.AlignTop }
                        Text { id: lim; Layout.fillWidth: true; text: backend.s.chats_limit_i; wrapMode: Text.WordWrap
                               color: Theme.text; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                    }
                }
            }
            // active hours
            ColumnLayout {
                spacing: 10
                Title { text: backend.s.active_title }
                Row2 {
                    CheckBoxX { text: backend.s.active_on; fontSize: Theme.fs; textColor: Theme.text
                                checked: root.st.activeOn === true; onToggled: (v) => backend.setSetting("activeOn", v) }
                    InfoTip { text: backend.s.active_i }
                    Item { Layout.fillWidth: true }
                }
                Row2 {
                    enabled: root.st.activeOn === true
                    opacity: enabled ? 1 : 0.45
                    Label2 { text: backend.s.active_row }
                    Label2 { text: backend.s.active_from; color: Theme.text2 }
                    TimeField { value: root.st.activeFrom; onCommitted: (v) => backend.setSetting("activeFrom", v) }
                    Label2 { text: backend.s.active_to; color: Theme.text2 }
                    TimeField { value: root.st.activeTo; onCommitted: (v) => backend.setSetting("activeTo", v) }
                    Item { Layout.fillWidth: true }
                }
                Hint { text: root.st.activeOn === true ? backend.s.active_hint : backend.s.active_off_hint }
            }
            // days off
            ColumnLayout {
                spacing: 10
                Title { text: backend.s.sett_blackout }
                Hint { text: backend.s.blackout_i }
                Row2 {
                    Btn { kind: "primary"; icon: "calendar"; text: backend.s.blackout_pick; onClicked: blackoutDlg.ask() }
                    Item { Layout.fillWidth: true }
                }
                Row2 {
                    Label2 { text: backend.s.blackout_from; color: Theme.text2 }
                    Field { id: bFrom; monoFont: true; implicitWidth: 104; placeholderText: "31.12.2026"; inputMask: "99.99.9999;_" }
                    Label2 { text: backend.s.blackout_to; color: Theme.text2 }
                    Field { id: bTo; monoFont: true; implicitWidth: 104; placeholderText: "02.01.2027"; inputMask: "99.99.9999;_" }
                    Btn {
                        text: backend.s.blackout_add
                        onClicked: {
                            var to = bTo.text.replace(/[_.]/g, "") === "" ? "" : bTo.text
                            if (backend.addBlackout(bFrom.text, to)) { bFrom.text = ""; bTo.text = ""; bErr.visible = false }
                            else bErr.visible = true
                        }
                    }
                    Item { Layout.fillWidth: true }
                }
                Text { id: bErr; visible: false; text: backend.s.blackout_bad; color: Theme.errorText
                       font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                Text { visible: (root.st.blackout || []).length === 0; text: backend.s.blackout_empty; color: Theme.text3
                       font.pixelSize: Theme.fs; font.family: Theme.font }
                Repeater {
                    model: root.st.blackout || []
                    Rectangle {
                        Layout.fillWidth: true; implicitHeight: 28; radius: Theme.radius; color: Theme.panel; border.color: Theme.border
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 4; spacing: 8
                            Rectangle { width: 8; height: 8; radius: 1; color: Theme.text3 }
                            Text { Layout.fillWidth: true
                                   text: modelData.from === modelData.to ? modelData.from : modelData.from + "  —  " + modelData.to
                                   color: Theme.text; font.pixelSize: Theme.fsSmall; font.family: Theme.mono }
                            IconBtn { icon: "trash"; size: 22; iconSize: 12; tip: backend.s.remove; onClicked: backend.removeBlackout(index) }
                        }
                    }
                }
            }
            // missed
            ColumnLayout {
                spacing: 10
                Title { text: backend.s.missed_title }
                Hint { text: backend.s.missed_q }
                Radio { Layout.fillWidth: true; text: backend.s.missed_asap; sub: backend.s.missed_asap_d
                        checked: root.st.missedPolicy === "asap"; onClicked: backend.setSetting("missedPolicy", "asap") }
                Radio { Layout.fillWidth: true; text: backend.s.missed_skip; sub: backend.s.missed_skip_d
                        checked: root.st.missedPolicy === "skip"; onClicked: backend.setSetting("missedPolicy", "skip") }
                Radio { Layout.fillWidth: true; text: backend.s.missed_nearest; sub: backend.s.missed_nearest_d
                        checked: root.st.missedPolicy === "nearest"; onClicked: backend.setSetting("missedPolicy", "nearest") }
                Row2 {
                    Layout.leftMargin: 21
                    opacity: root.st.missedPolicy === "nearest" ? 1 : 0.45
                    Label2 { text: backend.s.missed_dist }
                    NumField { value: root.st.missedDist; from: 0; to: 72; onCommitted: (v) => backend.setSetting("missedDist", v) }
                    Label2 { text: backend.s.missed_dist2; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
            }
            // text variants
            ColumnLayout {
                spacing: 10
                Title { text: backend.s.sett_variants }
                Hint { text: backend.s.variants_i }
                Row2 {
                    Label2 { text: backend.s.variant_order; Layout.preferredWidth: 160 }
                    Segmented {
                        current: root.st.variantOrder; segHeight: 24
                        options: [{ key: "round", label: backend.s.variant_order_round }, { key: "random", label: backend.s.variant_order_random }]
                        onPicked: (k) => backend.setSetting("variantOrder", k)
                    }
                    InfoTip { text: backend.s.variant_order_i }
                    Item { Layout.fillWidth: true }
                }
            }
            // summary to Saved Messages
            ColumnLayout {
                spacing: 10
                Title { text: backend.s.sett_summary }
                Row2 {
                    Label2 { text: backend.s.summary_daily; Layout.fillWidth: true }
                    Toggle { checked: root.st.summaryDaily === true; onToggled: (v) => backend.setSetting("summaryDaily", v) }
                }
                Row2 {
                    enabled: root.st.summaryDaily === true
                    opacity: enabled ? 1 : 0.45
                    Label2 { text: backend.s.summary_time }
                    TimeField { value: root.st.summaryTime || "00:00"; onCommitted: (v) => backend.setSetting("summaryTime", v) }
                    Item { Layout.fillWidth: true }
                }
                Hint { text: backend.s.summary_i }
            }
            // backup
            ColumnLayout {
                spacing: 10
                Title { text: backend.s.sett_backup }
                Hint { text: backend.s.backup_i }
                Row2 {
                    Btn { icon: "download"; text: backend.s.backup_export; onClicked: root.exportRequested() }
                    Btn { icon: "upload"; text: backend.s.backup_import; onClicked: root.importRequested() }
                    Item { Layout.fillWidth: true }
                }
                Hint { Layout.topMargin: 8; text: backend.s.backup_auto_i }
                Row2 {
                    Btn { icon: "folder"; text: backend.s.backup_auto_open; onClicked: backend.openBackups() }
                    Item { Layout.fillWidth: true }
                }
            }
            // system
            ColumnLayout {
                spacing: 12
                Title { text: backend.s.sett_system }
                Row2 {
                    Label2 { text: backend.s.autostart; Layout.fillWidth: true }
                    Toggle { checked: root.st.autostart; onToggled: (v) => backend.setSetting("autostart", v) }
                }
                Row2 {
                    Label2 { text: backend.s.keep_awake }
                    InfoTip { text: backend.s.keep_awake_i }
                    Item { Layout.fillWidth: true }
                    Toggle { checked: root.st.keepAwake; onToggled: (v) => backend.setSetting("keepAwake", v) }
                }
                Hint { text: backend.s.tray_hint_i }
            }
            // appearance
            ColumnLayout {
                spacing: 12
                Title { text: backend.s.sett_appearance }
                Row2 {
                    Label2 { text: backend.s.ui_variant; Layout.preferredWidth: 160 }
                    Segmented {
                        current: root.st.uiVariant; segHeight: 24
                        options: [{ key: "pult", label: backend.s.ui_pult }, { key: "planner", label: backend.s.ui_planner },
                                  { key: "messenger", label: backend.s.ui_messenger }, { key: "classic", label: backend.s.ui_classic }]
                        onPicked: (k) => backend.setSetting("uiVariant", k)
                    }
                    InfoTip { text: backend.s.ui_variant_i }
                    Item { Layout.fillWidth: true }
                }
                Row2 {
                    Label2 { text: backend.s.theme; Layout.preferredWidth: 160 }
                    Segmented {
                        current: root.st.theme; segHeight: 24
                        options: [{ key: "dark", label: backend.s.theme_dark }, { key: "light", label: backend.s.theme_light },
                                  { key: "system", label: backend.s.theme_system }]
                        onPicked: (k) => backend.setSetting("theme", k)
                    }
                    InfoTip { text: backend.s.theme_i }
                    Item { Layout.fillWidth: true }
                }
                Row2 {
                    Label2 { text: backend.s.font_size; Layout.preferredWidth: 160 }
                    Segmented {
                        current: root.st.fontSize; segHeight: 24
                        options: [{ key: "small", label: backend.s.font_small }, { key: "normal", label: backend.s.font_normal },
                                  { key: "large", label: backend.s.font_large }, { key: "xl", label: backend.s.font_xl }]
                        onPicked: (k) => backend.setSetting("fontSize", k)
                    }
                    InfoTip { text: backend.s.font_size_i }
                    Item { Layout.fillWidth: true }
                }
                Row2 {
                    Label2 { text: backend.s.density; Layout.preferredWidth: 160 }
                    Segmented {
                        current: root.st.density; segHeight: 24
                        options: [{ key: "normal", label: backend.s.density_normal }, { key: "compact", label: backend.s.density_compact }]
                        onPicked: (k) => backend.setSetting("density", k)
                    }
                    InfoTip { text: backend.s.density_i }
                    Item { Layout.fillWidth: true }
                }
                Row2 {
                    Label2 { text: backend.s.sett_zoom; Layout.preferredWidth: 160 }
                    IconBtn { icon: "minus"; size: 26; iconSize: 13; tip: backend.s.zoom_out; onClicked: backend.zoomStep(-1) }
                    Text { text: Math.round(backend.zoom * 100) + "%"; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.mono
                           horizontalAlignment: Text.AlignHCenter; Layout.preferredWidth: 46 }
                    IconBtn { icon: "plus"; size: 26; iconSize: 13; tip: backend.s.zoom_in; onClicked: backend.zoomStep(1) }
                    Btn { kind: "ghost"; implicitHeight: 26; text: backend.s.zoom_reset; enabled: backend.zoom !== 1; onClicked: backend.zoomReset() }
                    InfoTip { text: backend.s.zoom_i }
                    Item { Layout.fillWidth: true }
                }
                Row2 {
                    Label2 { text: backend.s.accent; Layout.preferredWidth: 160 }
                    Flow {
                    Layout.fillWidth: true; spacing: 6
                    Repeater {
                        model: root.st.accents || []
                        Item {
                            implicitWidth: sw.implicitWidth + 16; implicitHeight: 26
                            readonly property bool cur: (root.st.accent || "").toUpperCase() === modelData
                            Rectangle { anchors.fill: parent; radius: Theme.radius; color: am.containsMouse ? Theme.hover : "transparent"
                                        border.color: parent.cur ? Theme.text2 : Theme.border }
                            Row {
                                id: sw; anchors.centerIn: parent; spacing: 6
                                Rectangle { width: 14; height: 14; radius: Theme.radiusSmall; color: modelData; anchors.verticalCenter: parent.verticalCenter }
                                Text { text: backend.s.accent_names.split(",")[index]; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font
                                       anchors.verticalCenter: parent.verticalCenter }
                            }
                            MouseArea { id: am; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                        onClicked: backend.setSetting("accent", modelData) }
                        }
                    }
                    // any colour from the palette
                    Item {
                        readonly property bool cur: (root.st.accents || []).indexOf((root.st.accent || "").toUpperCase()) < 0
                        implicitWidth: cw.implicitWidth + 16; implicitHeight: 26
                        Rectangle { anchors.fill: parent; radius: Theme.radius; color: cm.containsMouse ? Theme.hover : "transparent"
                                    border.color: parent.cur ? Theme.text2 : Theme.border }
                        Row {
                            id: cw; anchors.centerIn: parent; spacing: 6
                            Rectangle { width: 14; height: 14; radius: Theme.radiusSmall; anchors.verticalCenter: parent.verticalCenter
                                        color: parent.parent.cur ? root.st.accent : "transparent"; border.color: Theme.text2
                                        Icon { visible: !parent.parent.parent.cur; anchors.centerIn: parent; name: "plus"; size: 10; stroke: 2.4 } }
                            Text { text: backend.s.accent_custom; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font
                                   anchors.verticalCenter: parent.verticalCenter }
                        }
                        MouseArea { id: cm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: { colorDlg.selectedColor = root.st.accent || "#2F6BEB"; colorDlg.open() } }
                    }
                    }
                }
                Row2 {
                    Label2 { text: backend.s.animations; Layout.preferredWidth: 160 }
                    Segmented {
                        current: root.st.animations; segHeight: 24
                        options: [{ key: "full", label: backend.s.anim_full }, { key: "simple", label: backend.s.anim_simple }, { key: "off", label: backend.s.anim_off }]
                        onPicked: (k) => backend.setSetting("animations", k)
                    }
                    Item { Layout.fillWidth: true }
                }
                Row2 {
                    Label2 { text: backend.s.language; Layout.preferredWidth: 160 }
                    Segmented {
                        current: backend.lang; segHeight: 24
                        options: [{ key: "ru", label: "Русский" }, { key: "en", label: "English" }]
                        onPicked: (k) => backend.setLang(k)
                    }
                    Item { Layout.fillWidth: true }
                }
            }
        }
    }
    BlackoutDialog { id: blackoutDlg }
    ColorDialog {
        id: colorDlg
        title: backend.s.accent
        onAccepted: backend.setSetting("accent", selectedColor.toString().slice(0, 7))
    }
}
