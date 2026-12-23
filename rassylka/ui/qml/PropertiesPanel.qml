import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Step «Расписание», left side: publication switches of the chat and how its days and time are chosen.
Rectangle {
    id: root
    color: Theme.panel
    readonly property var sel: backend.selectedInfo
    readonly property var sc: backend.schedule
    readonly property bool detailed: backend.mode === "detailed"
    property bool publicationSection: true   // false в шаге «Расписание» новых видов: включать чат — на странице «Чаты»
    readonly property bool showPublication: publicationSection && sel.has === true
    property var open: ({ pub: true, sched: true })
    signal backRequested()
    signal doneRequested(var button)
    property bool more: false
    readonly property bool diceReady: sc.canReroll === true && !sc.needSelect && open.sched
    function rollDice() { dice.roll() }
    function toggle(k) { var o = Object.assign({}, open); o[k] = !o[k]; open = o }

    component SectionHead: Rectangle {
        id: sh
        property string title: ""
        property string key: ""
        default property alias extra: ex.data
        Layout.fillWidth: true; implicitHeight: 26
        color: Theme.panelHeader
        Row {
            x: 12; anchors.verticalCenter: parent.verticalCenter; spacing: 4
            Icon { name: "down"; size: 10; stroke: 2.6; rotation: root.open[sh.key] ? 0 : -90; anchors.verticalCenter: parent.verticalCenter }
            Text { text: sh.title; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter }
        }
        HoverGlow {}
        MouseArea { anchors.fill: parent; onClicked: root.toggle(sh.key) }
        Item { id: ex; anchors.right: parent.right; anchors.rightMargin: 8; height: parent.height; width: childrenRect.width }
    }
    component PropRow: Item {
        id: pr
        property string label: ""
        property bool last: false
        default property alias value: v.data
        Layout.fillWidth: true; implicitHeight: 28
        Text { x: 14; width: 140; height: parent.height; verticalAlignment: Text.AlignVCenter; text: pr.label; elide: Text.ElideRight
               color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
        Item { id: v; anchors.right: parent.right; anchors.rightMargin: 12; height: parent.height; width: parent.width - 160 }
        Rectangle { visible: !pr.last; anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.lineInner }
    }
    component GridLabel: Text {
        color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
        Layout.preferredWidth: 100; elide: Text.ElideRight
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        // header: what is scheduled, and whose schedule it is — this chat's own or the common one
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: headCol.implicitHeight + 22
            color: "transparent"
            ColumnLayout {
                id: headCol
                x: 14; y: 11; width: parent.width - 28
                spacing: 8
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 2
                    Text { text: backend.s.sched_title; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold
                           font.family: Theme.font; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    Text { visible: root.sel.has === true && root.sc.scope !== "general"; text: backend.selectedTitle; color: Theme.text2; elide: Text.ElideRight
                           font.pixelSize: Theme.fs; font.family: Theme.font; Layout.fillWidth: true }
                }
                Segmented {
                    visible: root.sc.scope !== "general"
                    Layout.fillWidth: true; fill: true; segHeight: 30
                    current: root.sc.scope === "own" ? "own" : "common"
                    options: [{ key: "own", label: backend.s.sched_own }, { key: "common", label: backend.s.sched_common }]
                    onPicked: (k) => backend.setOwnSchedule(k === "own")
                }
                Text {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                    text: root.sc.scope === "own" ? backend.s.sched_own_hint
                        : root.sc.scope === "common" ? Theme.tr("sched_common_warn", [root.sc.commonCount || 0])
                        : Theme.tr("sched_general_hint", [root.sc.commonCount || 0])
                    color: root.sc.scope === "common" ? Theme.warn : Theme.text2
                }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
        }
        Flickable {
            id: propsFlick
            objectName: "propsFlick"
            Layout.fillWidth: true; Layout.fillHeight: true
            contentHeight: body.implicitHeight
            clip: true
            // the software renderer does not clip line icons (Shape): a layer cuts everything at the edge
            layer.enabled: Theme.softLayer
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { width: 6 }
            Rectangle { width: parent.width; height: Math.max(body.implicitHeight, propsFlick.height); color: Theme.panel }
            ColumnLayout {
                id: body
                width: parent.width
                spacing: 0

                // ── Публикация
                SectionHead { visible: root.showPublication; title: backend.s.sec_publication; key: "pub" }
                ColumnLayout {
                    visible: root.showPublication && root.open.pub
                    Layout.fillWidth: true; spacing: 0
                    PropRow {
                        label: backend.s.prop_enabled
                        Toggle { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                 checked: root.sel.enabled === true; onToggled: (v) => backend.setChannelEnabled(root.sel.id, v) }
                    }
                    PropRow {
                        visible: root.detailed && backend.editor.isChannel === true
                        label: backend.s.prop_delete_prev
                        Row {
                            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                            InfoTip { size: 13; text: backend.s.delete_prev_i; anchors.verticalCenter: parent.verticalCenter }
                            Toggle { checked: root.sel.deletePrevious === true; onToggled: (v) => backend.setDeletePrevious(v)
                                     anchors.verticalCenter: parent.verticalCenter }
                        }
                    }
                    PropRow {
                        last: true
                        label: backend.s.prop_text
                        Row {
                            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                            InfoTip { size: 13; text: backend.s.text_own_i; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: root.sel.own ? backend.s.label_own_short : backend.s.label_shared_short
                                   color: root.sel.own ? Theme.warn : Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font
                                   anchors.verticalCenter: parent.verticalCenter }
                        }
                    }
                }

                // ── Расписание
                SectionHead { title: backend.s.schedule; key: "sched" }
                GridLayout {
                    visible: root.open.sched
                    Layout.fillWidth: true
                    Layout.leftMargin: 14; Layout.rightMargin: 12; Layout.topMargin: 8; Layout.bottomMargin: 10
                    columns: 2; rowSpacing: 6; columnSpacing: 10

                    GridLabel { text: backend.s.pick_mode; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                    Segmented {
                        Layout.maximumWidth: 230
                        current: root.sc.datesMode ? "dates" : "repeat"; segHeight: 26
                        options: [{ key: "dates", label: backend.s.pick_dates }, { key: "repeat", label: backend.s.pick_repeat }]
                        onPicked: (k) => backend.setSchedule("dayMode", k === "dates" ? "dates" : "weekdays")
                    }
                    ColumnLayout {
                        visible: root.sc.datesMode === true
                        Layout.columnSpan: 2; Layout.fillWidth: true; Layout.topMargin: 4
                        spacing: 4
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8
                            Text { text: backend.s.picked_title; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
                            Text { visible: (root.sc.datesCount || 0) > 0; text: Theme.plural("picked_n", root.sc.datesCount || 0)
                                   color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                            Item { Layout.fillWidth: true }
                            Btn { visible: (root.sc.datesCount || 0) > 0; kind: "ghost"; implicitHeight: 24; text: backend.s.picked_clear
                                  onClicked: backend.clearPickedDays() }
                        }
                        Text { visible: (root.sc.datesCount || 0) === 0; Layout.fillWidth: true; wrapMode: Text.WordWrap
                               text: backend.s.picked_none; color: Theme.warn; font.pixelSize: Theme.fs; font.family: Theme.font }
                        Repeater {
                            model: root.sc.datesMode ? (root.sc.pickedDays || []) : []
                            Rectangle {
                                Layout.fillWidth: true; implicitHeight: 30
                                radius: Theme.radius; color: Theme.bg; border.color: Theme.border
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 6; anchors.rightMargin: 4; spacing: 8
                                    Icon { name: "calendar"; size: 14; color: Theme.info; Layout.leftMargin: 4 }
                                    Text { Layout.fillWidth: true; text: modelData.label; color: Theme.text; elide: Text.ElideRight
                                           font.pixelSize: Theme.fs; font.family: Theme.mono }
                                    TimeField {
                                        visible: root.sc.perDayTime === true
                                        implicitWidth: 86; implicitHeight: 24
                                        allowEmpty: true; emptyText: backend.s.day_time_ph
                                        value: modelData.time
                                        onCommitted: (v) => backend.setDayTime(modelData.date, v)
                                    }
                                    IconBtn { icon: "close"; size: 22; iconSize: 11; tip: backend.s.picked_remove
                                              onClicked: backend.unpickDay(modelData.date) }
                                }
                            }
                        }
                        RowLayout {
                            visible: (root.sc.datesCount || 0) > 0
                            Layout.fillWidth: true; Layout.topMargin: 2; spacing: 6
                            CheckBoxX { text: backend.s.per_day_time; fontSize: Theme.fs; textColor: Theme.text
                                        checked: root.sc.perDayTime === true; onToggled: (v) => backend.setSchedule("perDayTime", v) }
                            InfoTip { size: 13; text: backend.s.per_day_time_i }
                            Item { Layout.fillWidth: true }
                        }
                    }

                    GridLabel { visible: !root.sc.datesMode; text: backend.s.period }
                    // «Раз в [7] дней»
                    RowLayout {
                        visible: !root.sc.datesMode
                        Layout.fillWidth: true; spacing: 8
                        Text { text: backend.s.every_prefix; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
                        NumField { value: root.sc.period || 7; from: 1; to: 365; onCommitted: (v) => backend.setSchedule("period", v) }
                        Text { text: Theme.plural("days_word", root.sc.period || 7).replace(/^\d+\s*/, ""); color: Theme.text
                               font.pixelSize: Theme.fs; font.family: Theme.font }
                        InfoTip { size: 13; text: backend.s.period_i }
                        Item { Layout.fillWidth: true }
                    }

                    GridLabel { visible: !root.sc.datesMode; text: backend.s.prop_days }
                    RowLayout {
                        visible: !root.sc.datesMode
                        Layout.fillWidth: true; spacing: 4
                        WeekdayStrip {
                            visible: root.sc.period === 7 && root.sc.dayMode === "weekdays"
                            Layout.fillWidth: true
                            selected: root.sc.weekdays || []
                            onToggled: (d) => backend.setSchedule("weekday", d)
                        }
                        Text {
                            visible: !(root.sc.period === 7 && root.sc.dayMode === "weekdays")
                            Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font
                            text: root.sc.dayMode === "fixed" ? Theme.tr("fixed_day", [root.sc.fixedDay])
                                : root.sc.dayMode === "random_last_k" ? Theme.tr("last_k", [root.sc.lastK]) : backend.s.day_weekdays
                        }
                        // another day of the next publication, same time
                        Dice {
                            visible: root.sc.dayMode !== "fixed" && root.sc.nearest !== true
                            tip: backend.s.dice_day
                            onRolled: backend.rerollPart("day")
                        }
                    }
                    // the rule in plain words + «nearest day» instead of a random one
                    Item { visible: !root.sc.datesMode; implicitWidth: 1; implicitHeight: 1 }
                    Text { visible: !root.sc.datesMode && (root.sc.dayRule || "") !== ""; Layout.fillWidth: true
                           wrapMode: Text.WordWrap; text: root.sc.dayRule || ""; color: Theme.text2
                           font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                    Item { visible: !root.sc.datesMode && root.sc.dayMode !== "fixed"; implicitWidth: 1; implicitHeight: 1 }
                    Row {
                        visible: !root.sc.datesMode && root.sc.dayMode !== "fixed"
                        spacing: 6
                        CheckBoxX { text: backend.s.nearest; fontSize: Theme.fs; textColor: Theme.text
                                    checked: root.sc.nearest === true; onToggled: (v) => backend.setSchedule("nearest", v) }
                        InfoTip { size: 13; text: backend.s.nearest_i; anchors.verticalCenter: parent.verticalCenter }
                    }

                    GridLabel { text: backend.s.time_mode }
                    Segmented {
                        Layout.fillWidth: true; fill: true; segHeight: 26
                        current: root.sc.timeMode || "random_range"
                        options: [{ key: "random_range", label: backend.s.time_random_short }, { key: "fixed", label: backend.s.time_fixed_short }]
                        onPicked: (k) => backend.setSchedule("timeMode", k)
                    }
                    Item { implicitWidth: 1; implicitHeight: 1 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 4
                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: 24; radius: Theme.radius; color: Theme.bg; border.color: Theme.border
                            Row {
                                anchors.centerIn: parent; spacing: 2
                                TimeField {
                                    visible: root.sc.timeMode === "random_range"; background: null; implicitWidth: 44; implicitHeight: 22
                                    value: root.sc.timeFrom || "14:00"; onCommitted: (v) => backend.setSchedule("timeFrom", v)
                                }
                                Text { visible: root.sc.timeMode === "random_range"; text: "–"; color: Theme.text
                                       font.pixelSize: Theme.fsSmall; font.family: Theme.mono; anchors.verticalCenter: parent.verticalCenter }
                                TimeField {
                                    visible: root.sc.timeMode === "random_range"; background: null; implicitWidth: 44; implicitHeight: 22
                                    value: root.sc.timeTo || "16:00"; onCommitted: (v) => backend.setSchedule("timeTo", v)
                                }
                                TimeField {
                                    visible: root.sc.timeMode === "fixed"; background: null; implicitWidth: 52; implicitHeight: 22
                                    value: root.sc.timeFixed || "10:00"; onCommitted: (v) => backend.setSchedule("timeFixed", v)
                                }
                            }
                        }
                        Dice {
                            visible: root.sc.timeMode === "random_range"
                            tip: backend.s.dice_range
                            onRolled: backend.randomRange()
                        }
                    }

                    GridLabel { text: backend.s.prop_next }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 4
                        Text { Layout.fillWidth: true; text: root.sc.next || "—"; color: Theme.info; font.pixelSize: Theme.fsSmall
                               font.family: Theme.mono; elide: Text.ElideRight }
                        Dice {
                            id: dice
                            canRoll: root.sc.timeMode === "random_range"
                            tip: root.sc.timeMode === "random_range" ? backend.s.dice_time : backend.s.reroll_disabled
                            onRolled: backend.rerollPart("time")
                        }
                    }

                    Text {
                        visible: !root.sc.datesMode
                        Layout.columnSpan: 2
                        text: (root.more ? "▴ " : "▾ ") + (root.more ? backend.s.less_options : backend.s.more_options)
                        color: moreMa.containsMouse ? Theme.text : Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                        MouseArea { id: moreMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.more = !root.more }
                    }
                    GridLabel { visible: root.more && !root.sc.datesMode; text: backend.s.day_mode }
                    RowLayout {
                        visible: root.more && !root.sc.datesMode; Layout.fillWidth: true; spacing: 6
                    ComboX {
                        Layout.fillWidth: true
                        textRole: "label"
                        readonly property var keys: ["weekdays", "random_last_k", "fixed"]
                        model: [{ label: backend.s.day_weekdays }, { label: backend.s.day_last_k }, { label: backend.s.day_fixed }]
                        currentIndex: keys.indexOf(root.sc.dayMode)
                        onActivated: (i) => backend.setSchedule("dayMode", keys[i])
                    }
                    InfoTip { size: 13; text: backend.s.day_mode_i }
                    }
                    GridLabel { visible: root.more && root.sc.dayMode === "random_last_k"; text: backend.s.last_k_short }
                    NumField { visible: root.more && root.sc.dayMode === "random_last_k"; value: root.sc.lastK || 1; from: 1; to: root.sc.period || 7
                               onCommitted: (v) => backend.setSchedule("lastK", v) }
                    GridLabel { visible: root.more && root.sc.dayMode === "fixed"; text: backend.s.fixed_day_short }
                    NumField { visible: root.more && root.sc.dayMode === "fixed"; value: root.sc.fixedDay || 1; from: 1; to: root.sc.period || 7
                               onCommitted: (v) => backend.setSchedule("fixedDay", v) }
                    GridLabel { visible: root.more && !root.sc.datesMode; text: backend.s.cycle_start_short }
                    Field {
                        visible: root.more && !root.sc.datesMode; Layout.fillWidth: true; monoFont: true
                        text: root.sc.cycleStart || ""; inputMask: "99.99.9999"
                        onEditingFinished: if (text !== root.sc.cycleStart) backend.setSchedule("cycleStart", text)
                    }
                    WarnLine { Layout.columnSpan: 2; text: root.sc.warnOutside || "" }
                    WarnLine { Layout.columnSpan: 2; text: root.sc.warnFull || "" }
                }

                Item { Layout.preferredHeight: 6 }
            }
        }
        // back to step 1 — at the bottom of this panel, so no empty row is needed under the islands
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: 48
            color: Theme.panel
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            Btn { anchors.left: parent.left; anchors.leftMargin: 12; anchors.verticalCenter: parent.verticalCenter
                  icon: "back"; implicitHeight: 32; text: backend.s.step_back; onClicked: root.backRequested() }
            Btn { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
                  visible: root.publicationSection          // the other layouts have «Готово» in their bottom bar
                  kind: "primary"; icon: "check"; implicitHeight: 32; text: backend.s.pt_done; onClicked: root.doneRequested(this) }
        }
    }
}
