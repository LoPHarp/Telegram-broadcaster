import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Статистика»: what went out over a period. Filters in one row on top, then headline numbers, posts per day
// (stacked: published + errors), per chat (bars on one baseline), the chats that fail most, and the hours.
// Charts are plain QtQuick (the build has no QtCharts); colours from Theme.chart*, validated for both themes.
Item {
    id: root
    readonly property var st: backend.stats
    readonly property var tt: st.totals || ({})
    signal openChat(int id)

    component Title: Text { color: Theme.text; font.pixelSize: Math.round(14 * Theme.grow); font.weight: Font.DemiBold; font.family: Theme.font }
    component Sub: Text { color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font; wrapMode: Text.WordWrap }
    component Card: Rectangle {
        Layout.fillWidth: true
        radius: Theme.radius; color: Theme.bg; border.color: Theme.border
    }
    component Swatch: Row {
        property color c
        property string label
        spacing: 6
        Rectangle { width: 10; height: 10; radius: 2; color: parent.c; anchors.verticalCenter: parent.verticalCenter }
        Text { text: parent.label; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
               anchors.verticalCenter: parent.verticalCenter }
    }
    // stat tile: label · value · optional note
    component Tile: Card {
        property string label
        property string value
        property string note
        property color noteColor: Theme.text2
        implicitHeight: tcol.implicitHeight + 24
        Layout.preferredWidth: 10
        ColumnLayout {
            id: tcol
            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 12
            spacing: 4
            Text { text: parent.parent.label; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            Text { text: parent.parent.value; color: Theme.text; font.pixelSize: Math.round(26 * Theme.grow)
                   font.weight: Font.DemiBold; font.family: Theme.font }
            Text { text: parent.parent.note || " "; color: parent.parent.noteColor; Layout.fillWidth: true
                   elide: Text.ElideRight; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
        }
    }

    Flickable {
        objectName: "statsFlick"
        anchors.fill: parent
        contentHeight: col.implicitHeight + 40
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { width: 6 }
        ColumnLayout {
            id: col
            x: 24; y: 20; width: Math.min(1000, parent.width - 48)
            spacing: 14

            // ---- filters: one row above everything
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Title { text: backend.s.stats_title }
                Text { text: root.st.periodText || ""; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font
                       Layout.alignment: Qt.AlignBaseline }
                Item { Layout.fillWidth: true }
                Segmented {
                    current: root.st.period || "30"; segHeight: 24
                    options: [{ key: "7", label: backend.s.stats_7 }, { key: "30", label: backend.s.stats_30 },
                              { key: "90", label: backend.s.stats_90 }, { key: "all", label: backend.s.stats_all }]
                    onPicked: (k) => backend.setStatsPeriod(k)
                }
                ComboX {
                    implicitWidth: 200; textRole: "label"; model: root.st.channels || []
                    currentIndex: root.st.channelIndex || 0
                    onActivated: (i) => backend.setStatsChannel(root.st.channels[i].id)
                }
            }

            // ---- headline numbers
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Tile { Layout.fillWidth: true; label: backend.s.stats_sent; value: String(root.tt.sent || 0)
                       note: root.st.deltaText || ""
                       noteColor: (root.st.deltaUp || 0) > 0 ? Theme.ok : (root.st.deltaUp || 0) < 0 ? Theme.errorText : Theme.text2 }
                Tile { Layout.fillWidth: true; label: backend.s.stats_rate; value: root.st.rateText || "—"
                       note: Theme.tr("stats_rate_note", [root.tt.sent || 0, (root.tt.sent || 0) + (root.tt.errors || 0)]) }
                Tile { Layout.fillWidth: true; label: backend.s.stats_errors; value: String(root.tt.errors || 0)
                       note: (root.tt.skipped || 0) > 0 ? Theme.tr("stats_skipped", [root.tt.skipped]) : ""
                       noteColor: Theme.text2 }
                Tile { Layout.fillWidth: true; label: backend.s.stats_views; value: Number(root.tt.views || 0).toLocaleString(Qt.locale("ru_RU"), "f", 0)
                       note: backend.s.stats_views_note }
            }

            Text {
                visible: root.st.empty === true
                Layout.fillWidth: true; Layout.topMargin: 20; horizontalAlignment: Text.AlignHCenter
                text: backend.s.stats_empty; color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font
            }

            // ---- posts per day: stacked columns on one baseline, hover tooltip per column
            Card {
                visible: root.st.empty !== true
                implicitHeight: 268
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 14; spacing: 8
                    RowLayout {
                        Layout.fillWidth: true; spacing: 14
                        Text { text: root.st.weekly ? backend.s.stats_by_week : backend.s.stats_by_day; color: Theme.text
                               font.pixelSize: Theme.fs; font.weight: Font.Medium; font.family: Theme.font }
                        Item { Layout.fillWidth: true }
                        Swatch { c: Theme.chartSent; label: backend.s.stats_legend_sent }
                        Swatch { c: Theme.chartError; label: backend.s.stats_legend_errors }
                    }
                    Item {
                        id: plot
                        Layout.fillWidth: true; Layout.fillHeight: true
                        readonly property var days: root.st.byDay || []
                        readonly property int axTop: (root.st.axis || [4, 1])[0]
                        readonly property int step: (root.st.axis || [4, 1])[1]
                        readonly property real axisW: 30
                        readonly property real baseH: height - 20       // room for the date labels
                        readonly property real slot: days.length ? (width - axisW) / days.length : 0
                        readonly property real barW: Math.max(2, Math.min(24, slot * 0.62))
                        property int hover: -1
                        // gridlines + values: hairline, recessive
                        Repeater {
                            model: plot.step > 0 ? Math.round(plot.axTop / plot.step) + 1 : 0
                            Item {
                                readonly property real yy: plot.baseH - plot.baseH * (index * plot.step) / plot.axTop
                                Rectangle { x: plot.axisW; y: parent.yy; width: plot.width - plot.axisW; height: 1
                                            color: index === 0 ? Theme.borderStrong : Theme.chartGrid }
                                Text { x: 0; width: plot.axisW - 6; y: parent.yy - height / 2; horizontalAlignment: Text.AlignRight
                                       text: index * plot.step; color: Theme.text3; font.pixelSize: 10; font.family: Theme.mono }
                            }
                        }
                        Repeater {
                            model: plot.days
                            Item {
                                id: colItem
                                readonly property var d: modelData
                                readonly property real hSent: plot.baseH * d.sent / plot.axTop
                                readonly property real hErr: plot.baseH * d.errors / plot.axTop
                                x: plot.axisW + index * plot.slot; width: plot.slot; height: plot.height
                                // hover band (bigger than the mark)
                                Rectangle { anchors.fill: parent; anchors.bottomMargin: 20; color: Theme.rowHover
                                            visible: plot.hover === index }
                                // published: square at the baseline, 4 px rounded top when nothing sits on it
                                Rectangle {
                                    visible: colItem.hSent > 0
                                    width: plot.barW; x: (parent.width - width) / 2
                                    height: colItem.hSent; y: plot.baseH - height
                                    radius: colItem.d.errors > 0 ? 0 : Math.min(4, width / 2, height)
                                    color: Theme.chartSent
                                    Rectangle { visible: parent.radius > 0; width: parent.width; height: Math.min(parent.height, 4)
                                                anchors.bottom: parent.bottom; color: parent.color }
                                }
                                // errors on top, 2 px surface gap between the segments
                                Rectangle {
                                    visible: colItem.hErr > 0
                                    width: plot.barW; x: (parent.width - width) / 2
                                    height: Math.max(2, colItem.hErr - (colItem.hSent > 0 ? 2 : 0))
                                    y: plot.baseH - colItem.hSent - colItem.hErr
                                    radius: Math.min(4, width / 2, height); color: Theme.chartError
                                    Rectangle { width: parent.width; height: Math.min(parent.height, 4); anchors.bottom: parent.bottom
                                                color: parent.color; visible: colItem.hSent === 0 || true }
                                }
                                // a date under every n-th column
                                Text {
                                    readonly property int every: Math.max(1, Math.ceil(36 / Math.max(1, plot.slot)))
                                    visible: index % every === 0
                                    anchors.horizontalCenter: parent.horizontalCenter; y: plot.baseH + 5
                                    text: colItem.d.short; color: Theme.text3; font.pixelSize: 10; font.family: Theme.mono
                                }
                                MouseArea { id: cma; anchors.fill: parent; hoverEnabled: true
                                            onContainsMouseChanged: plot.hover = containsMouse ? index : (plot.hover === index ? -1 : plot.hover) }
                                Tip { shown: cma.containsMouse; delay: 0
                                      text: colItem.d.label + "\n" + Theme.tr("stats_tip_day", [colItem.d.sent, colItem.d.errors])
                                            + (colItem.d.views > 0 ? "\n" + Theme.tr("stats_tip_views", [colItem.d.views]) : "") }
                            }
                        }
                    }
                }
            }

            // ---- per chat: bars on one baseline, figure at the end
            Card {
                visible: (root.st.byChat || []).length > 0
                implicitHeight: chatCol.implicitHeight + 28
                ColumnLayout {
                    id: chatCol
                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 14
                    spacing: 6
                    RowLayout {
                        Layout.fillWidth: true; spacing: 14
                        Text { text: backend.s.stats_by_chat; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.Medium
                               font.family: Theme.font }
                        Item { Layout.fillWidth: true }
                        Swatch { c: Theme.chartSent; label: backend.s.stats_legend_sent }
                        Swatch { c: Theme.chartError; label: backend.s.stats_legend_errors }
                    }
                    Repeater {
                        model: root.st.byChat || []
                        Item {
                            id: chRow
                            readonly property var c: modelData
                            readonly property real full: Math.max(1, root.st.maxChat || 1)
                            Layout.fillWidth: true; implicitHeight: Math.round(26 * Theme.grow)
                            Rectangle { anchors.fill: parent; color: rma.containsMouse ? Theme.rowHover : "transparent"; radius: Theme.radiusSmall }
                            Text { id: nm; x: 6; width: 190; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight
                                   text: chRow.c.title; color: chRow.c.enabled ? Theme.text : Theme.text2
                                   font.pixelSize: Theme.fs; font.family: Theme.font }
                            Item {
                                id: track
                                anchors.left: nm.right; anchors.leftMargin: 10; anchors.right: fig.left; anchors.rightMargin: 10
                                height: Math.round(12 * Theme.grow); anchors.verticalCenter: parent.verticalCenter
                                Rectangle { // published, square at the baseline
                                    id: sBar
                                    width: track.width * chRow.c.sent / chRow.full; height: parent.height
                                    visible: width > 0; color: Theme.chartSent
                                    radius: chRow.c.errors > 0 ? 0 : Math.min(4, height / 2)
                                    Rectangle { visible: parent.radius > 0; width: Math.min(parent.width, 4); height: parent.height; color: parent.color }
                                }
                                Rectangle { // errors after a 2 px gap, rounded end
                                    x: sBar.visible ? sBar.width + 2 : 0
                                    width: Math.max(2, track.width * chRow.c.errors / chRow.full - (sBar.visible ? 2 : 0)); height: parent.height
                                    visible: chRow.c.errors > 0; color: Theme.chartError; radius: Math.min(4, height / 2)
                                    Rectangle { width: Math.min(parent.width, 4); height: parent.height; color: parent.color }
                                }
                            }
                            Text { id: fig; anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter
                                   width: 110; horizontalAlignment: Text.AlignRight
                                   text: chRow.c.sent + (chRow.c.rate !== null && chRow.c.errors > 0 ? "  ·  " + chRow.c.rate + " %" : "")
                                   color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font; font.features: { "tnum": 1 } }
                            MouseArea { id: rma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                        onClicked: root.openChat(chRow.c.id) }
                            Tip { shown: rma.containsMouse; delay: 200
                                  text: chRow.c.title + "\n" + Theme.tr("stats_tip_day", [chRow.c.sent, chRow.c.errors])
                                        + (chRow.c.rate !== null ? "\n" + Theme.tr("stats_tip_rate", [chRow.c.rate]) : "")
                                        + (chRow.c.avgViews !== null ? "\n" + Theme.tr("stats_tip_avg", [chRow.c.avgViews]) : "")
                                        + "\n" + backend.s.stats_tip_open }
                        }
                    }
                }
            }

            // ---- chats that fail most
            Card {
                visible: (root.st.problems || []).length > 0
                implicitHeight: probCol.implicitHeight + 28
                ColumnLayout {
                    id: probCol
                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 14
                    spacing: 2
                    Text { text: backend.s.stats_problems; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.Medium
                           font.family: Theme.font }
                    Sub { Layout.fillWidth: true; text: backend.s.stats_problems_i; Layout.bottomMargin: 6 }
                    Repeater {
                        model: root.st.problems || []
                        Rectangle {
                            id: pr
                            readonly property var p: modelData
                            Layout.fillWidth: true; implicitHeight: prc.implicitHeight + 12
                            color: pma.containsMouse ? Theme.rowHover : "transparent"; radius: Theme.radiusSmall
                            RowLayout {
                                id: prc
                                anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                anchors.leftMargin: 6; anchors.rightMargin: 6; spacing: 10
                                Icon { name: "warn"; size: 13; stroke: 2; color: Theme.errorText; Layout.alignment: Qt.AlignTop }
                                ColumnLayout {
                                    Layout.fillWidth: true; spacing: 1
                                    Text { text: pr.p.title + "  ·  " + Theme.plural("errors", pr.p.errors)
                                           color: Theme.text; font.pixelSize: Theme.fs; font.family: Theme.font }
                                    Text { Layout.fillWidth: true; text: pr.p.when + " — " + pr.p.reason; color: Theme.text2
                                           elide: Text.ElideRight; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                                }
                                Text { text: backend.s.stats_open_chat; color: pma.containsMouse ? Theme.infoLight : Theme.info
                                       font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                            }
                            MouseArea { id: pma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                        onClicked: root.openChat(pr.p.id) }
                        }
                    }
                }
            }

            // ---- hours: when posts actually went out; the busiest hour in the series colour, the rest grey
            Card {
                visible: root.st.empty !== true && (root.tt.sent || 0) > 0
                implicitHeight: 150
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 14; spacing: 6
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: backend.s.stats_hours; color: Theme.text; font.pixelSize: Theme.fs; font.weight: Font.Medium
                               font.family: Theme.font }
                        Item { Layout.fillWidth: true }
                        Text { text: root.st.bestText || ""; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                    }
                    Item {
                        id: hp
                        Layout.fillWidth: true; Layout.fillHeight: true
                        readonly property var hrs: root.st.hours || []
                        readonly property int mx: Math.max(1, Math.max.apply(null, hrs.length ? hrs : [1]))
                        readonly property real slot: width / 24
                        Rectangle { y: hp.height - 16; width: parent.width; height: 1; color: Theme.borderStrong }
                        Repeater {
                            model: 24
                            Item {
                                x: index * hp.slot; width: hp.slot; height: hp.height
                                readonly property int v: hp.hrs[index] || 0
                                Rectangle {
                                    visible: parent.v > 0
                                    width: Math.min(16, hp.slot * 0.6); x: (parent.width - width) / 2
                                    height: (hp.height - 22) * parent.v / hp.mx; y: hp.height - 16 - height
                                    radius: Math.min(3, width / 2); color: parent.v > 0 && parent.v === root.st.topHourCount ? Theme.chartSent : Theme.chartDim
                                    Rectangle { width: parent.width; height: Math.min(parent.height, 3); anchors.bottom: parent.bottom; color: parent.color }
                                }
                                Text { visible: index % 3 === 0; anchors.horizontalCenter: parent.horizontalCenter; y: hp.height - 13
                                       text: (index < 10 ? "0" : "") + index; color: Theme.text3; font.pixelSize: 10; font.family: Theme.mono }
                                MouseArea { id: hma; anchors.fill: parent; hoverEnabled: true }
                                Tip { shown: hma.containsMouse && parent.v > 0; delay: 0
                                      text: Theme.tr("stats_tip_hour", [(index < 10 ? "0" : "") + index, parent.v]) }
                            }
                        }
                    }
                }
            }
        }
    }
}
