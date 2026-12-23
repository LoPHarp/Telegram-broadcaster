import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Статистика»: what went out over a period. Filters in one row on top, then headline numbers, posts per day
// (stacked: published + errors), when posts go out (weekday × hour), views per day, per chat (bars on one
// baseline) and the chats that fail most. The figures grow in when the page opens or the period changes.
// Charts are plain QtQuick (the build has no QtCharts); colours from Theme.chart*, validated for both themes.
Item {
    id: root
    readonly property var st: backend.stats
    readonly property var tt: st.totals || ({})
    signal openChat(int id)
    readonly property bool wide: col.width >= 860      // two cards in a row
    property bool allChats: false
    readonly property int chatsShown: 8
    // 0→1 when the page opens and on another period or chat, not on every refresh of the numbers
    property real grow: 1
    readonly property string view: (st.period || "") + "/" + (st.channel || 0)
    onViewChanged: replay()
    onVisibleChanged: if (visible) replay()
    function replay() { if (Theme.anim && visible) growAnim.restart(); else { growAnim.stop(); grow = 1 } }
    NumberAnimation { id: growAnim; target: root; property: "grow"; from: 0; to: 1; duration: 900; easing.type: Easing.OutCubic }
    // the i-th mark of n starts a little later than the one before it
    function part(i, n) { return Math.max(0, Math.min(1, grow * 1.5 - 0.5 * (n > 1 ? i / (n - 1) : 0))) }
    function num(v) { return Number(Math.round(v)).toLocaleString(Qt.locale("ru_RU"), "f", 0) }
    function wash(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }

    component Title: Text { color: Theme.text; font.pixelSize: Math.round(14 * Theme.grow); font.weight: Font.DemiBold; font.family: Theme.font }
    component Sub: Text { color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font; wrapMode: Text.WordWrap }
    component Card: Rectangle {
        Layout.fillWidth: true
        radius: 8; color: Theme.bg; border.color: Theme.border
    }
    component Head: Text { color: Theme.text; font.pixelSize: Theme.fsText; font.weight: Font.DemiBold; font.family: Theme.font }
    // a line with a wash under it: [0..1] values over the whole width
    // (Canvas, not Shape: the software renderer draws a changing Shape past the edge of a scrolled page)
    component Line: Canvas {
        id: ln
        property var vals: []
        property color c: Theme.chartSent
        property real k: 1
        onValsChanged: requestPaint()
        onKChanged: requestPaint()
        onCChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            var g = getContext("2d"), n = vals.length
            g.reset()
            if (n < 2) return
            function trace() { for (var i = 0; i < n; ++i) g.lineTo(1 + (width - 2) * i / (n - 1), 2 + (height - 3) * (1 - vals[i] * k)) }
            var wash = g.createLinearGradient(0, 0, 0, height)
            wash.addColorStop(0, root.wash(c, 0.32)); wash.addColorStop(1, root.wash(c, 0.02))
            g.fillStyle = wash; g.beginPath(); g.moveTo(1, height); trace(); g.lineTo(width - 1, height); g.closePath(); g.fill()
            g.strokeStyle = c; g.lineWidth = 2; g.lineJoin = "round"; g.lineCap = "round"; g.beginPath(); trace(); g.stroke()
        }
    }
    component Swatch: Row {
        property color c
        property string label
        spacing: 6
        Rectangle { width: 10; height: 10; radius: 2; color: parent.c; anchors.verticalCenter: parent.verticalCenter }
        Text { text: parent.label; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font
               anchors.verticalCenter: parent.verticalCenter }
    }
    // stat tile: label · value · note, with a small picture on the right when there is room for it
    component Tile: Card {
        id: tile
        property string label
        property string value
        property string note
        property color noteColor: Theme.text2
        property string mark: ""                      // an icon before the note
        default property alias picture: pic.data
        implicitHeight: tcol.implicitHeight + 26
        Layout.preferredWidth: 10
        ColumnLayout {
            id: tcol
            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 13
            spacing: 4
            Text { text: tile.label; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            Text { text: tile.value; color: Theme.text; font.pixelSize: Math.round(28 * Theme.grow)
                   font.weight: Font.Bold; font.family: Theme.font }
            RowLayout {
                Layout.fillWidth: true; spacing: 4
                Icon { visible: tile.mark !== ""; name: tile.mark || "up"; size: 12; stroke: 2.4; color: tile.noteColor }
                Text { text: tile.note || " "; color: tile.noteColor; Layout.fillWidth: true
                       elide: Text.ElideRight; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            }
        }
        Item { id: pic; visible: tile.width > 200; anchors.right: parent.right; anchors.rightMargin: 14; y: 14
               width: Math.min(84, tile.width * 0.36); height: 44 }
    }

    Flickable {
        objectName: "statsFlick"
        layer.enabled: Theme.softLayer
        anchors.fill: parent
        contentHeight: col.implicitHeight + 40
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { width: 6 }
        ColumnLayout {
            id: col
            x: 24; y: 20; width: Math.min(1180, parent.width - 48)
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
                Tile {
                    Layout.fillWidth: true; label: backend.s.stats_sent; value: root.num((root.tt.sent || 0) * root.grow)
                    note: root.st.deltaText || ""
                    mark: (root.st.deltaUp || 0) > 0 ? "up" : (root.st.deltaUp || 0) < 0 ? "down" : ""
                    noteColor: (root.st.deltaUp || 0) > 0 ? Theme.ok : (root.st.deltaUp || 0) < 0 ? Theme.errorText : Theme.text2
                    Row {  // the last days in small columns
                        id: spark
                        anchors.fill: parent; spacing: 2
                        readonly property var last: (root.st.byDay || []).slice(-14)
                        readonly property int mx: Math.max.apply(null, [1].concat(last.map(function (d) { return d.sent })))
                        Repeater { model: spark.last
                                   Rectangle { width: Math.max(1, (spark.width - 2 * (spark.last.length - 1)) / spark.last.length)
                                               height: Math.max(2, spark.height * modelData.sent / spark.mx * root.part(index, spark.last.length))
                                               anchors.bottom: parent.bottom; radius: Math.min(2, height / 2)
                                               color: modelData.sent > 0 ? Theme.chartSent : Theme.chartGrid } }
                    }
                }
                Tile {
                    id: rateTile
                    Layout.fillWidth: true; label: backend.s.stats_rate
                    readonly property bool known: root.tt.rate !== undefined && root.tt.rate !== null
                    value: known ? Math.round(root.tt.rate * root.grow) + " %" : "—"
                    note: Theme.tr("stats_rate_note", [root.tt.sent || 0, (root.tt.sent || 0) + (root.tt.errors || 0)])
                    Canvas {  // a ring filled to the share
                        id: ring
                        width: 48; height: 48; anchors.right: parent.right
                        readonly property real share: rateTile.known ? root.tt.rate / 100 * root.grow : 0
                        readonly property color on: Theme.chartSent
                        readonly property color off: Theme.chartGrid
                        onShareChanged: requestPaint()
                        onOnChanged: requestPaint()
                        onOffChanged: requestPaint()
                        onPaint: {
                            var g = getContext("2d")
                            g.reset(); g.lineWidth = 6; g.lineCap = "round"
                            g.strokeStyle = off; g.beginPath(); g.arc(24, 24, 20, 0, 2 * Math.PI); g.stroke()
                            if (share <= 0) return
                            g.strokeStyle = on; g.beginPath(); g.arc(24, 24, 20, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * Math.min(0.9999, share)); g.stroke()
                        }
                    }
                }
                Tile {
                    Layout.fillWidth: true; label: backend.s.stats_errors; value: root.num((root.tt.errors || 0) * root.grow)
                    note: (root.tt.skipped || 0) > 0 ? Theme.tr("stats_skipped", [root.tt.skipped]) : ""
                    Icon { anchors.right: parent.right; y: 4; name: (root.tt.errors || 0) > 0 ? "warn" : "check"; size: 34; stroke: 1.8
                           color: (root.tt.errors || 0) > 0 ? Theme.errorText : Theme.ok; opacity: 0.85 }
                }
                Tile {
                    Layout.fillWidth: true; label: backend.s.stats_views; value: root.num((root.tt.views || 0) * root.grow)
                    note: backend.s.stats_views_note
                    Line { anchors.fill: parent; c: Theme.chartViews; k: root.grow; visible: (root.tt.views || 0) > 0
                           vals: { var v = (root.st.byDay || []).map(function (d) { return d.views }).filter(function (x) { return x > 0 }).slice(-14)
                                   var m = Math.max.apply(null, [1].concat(v)); return v.map(function (x) { return x / m }) } }
                }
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
                        Head { text: root.st.weekly ? backend.s.stats_by_week : backend.s.stats_by_day }
                        Item { Layout.fillWidth: true }
                        Swatch { c: Theme.chartSent; label: backend.s.stats_legend_sent }
                        Swatch { c: Theme.chartError; label: backend.s.stats_legend_errors }
                    }
                    Item {
                        id: plot
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.topMargin: 4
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
                                readonly property real gr: root.part(index, plot.days.length)
                                readonly property real hSent: plot.baseH * d.sent / plot.axTop * gr
                                readonly property real hErr: plot.baseH * d.errors / plot.axTop * gr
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
                                    color: plot.hover === index ? Qt.lighter(Theme.chartSent, 1.15) : Theme.chartSent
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
                                                color: parent.color }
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

            GridLayout {
                Layout.fillWidth: true
                visible: root.st.empty !== true && (root.tt.sent || 0) > 0
                columns: root.wide && viewsCard.visible ? 2 : 1; columnSpacing: 14; rowSpacing: 14
                // ---- weekday × hour: the darker the cell (lighter in the dark theme), the more posts
                Card {
                    Layout.preferredWidth: 10
                    implicitHeight: 250
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 14; spacing: 8
                        RowLayout {
                            Layout.fillWidth: true; spacing: 10
                            Head { text: backend.s.stats_week }
                            Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight; text: root.st.bestText || ""
                                   color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                        }
                        Item {
                            id: heat
                            Layout.fillWidth: true; Layout.fillHeight: true
                            readonly property var wd: backend.s.wd_short.split(",")
                            readonly property real cw: (width - 26) / 24
                            readonly property real ch: (height - 18) / 7
                            Repeater { model: 7
                                       Text { x: 0; y: index * heat.ch + (heat.ch - height) / 2; text: heat.wd[index]; color: Theme.text3
                                              font.pixelSize: 10; font.family: Theme.font } }
                            Repeater { model: 8
                                       Text { x: 26 + index * 3 * heat.cw + (heat.cw - width) / 2; y: heat.height - 13; text: (index * 3 < 10 ? "0" : "") + index * 3
                                              color: Theme.text3; font.pixelSize: 10; font.family: Theme.mono } }
                            Repeater {
                                model: 168
                                Rectangle {
                                    readonly property int wdN: Math.floor(index / 24)
                                    readonly property int hr: index % 24
                                    readonly property int v: ((root.st.week || [])[wdN] || [])[hr] || 0
                                    x: 26 + hr * heat.cw + 1; y: wdN * heat.ch + 1; width: Math.max(2, heat.cw - 2); height: Math.max(2, heat.ch - 2)
                                    radius: 3
                                    color: v > 0 ? root.wash(Theme.chartSent, (0.25 + 0.75 * v / Math.max(1, root.st.weekMax || 1)) * root.part(hr, 24)) : Theme.rowHover
                                    border.width: hma.containsMouse && v > 0 ? 1.5 : 0; border.color: Theme.text
                                    MouseArea { id: hma; anchors.fill: parent; anchors.margins: -1; hoverEnabled: true }
                                    Tip { shown: hma.containsMouse && parent.v > 0; delay: 0
                                          text: Theme.tr("stats_tip_hour", [heat.wd[parent.wdN], (parent.hr < 10 ? "0" : "") + parent.hr, parent.v]) }
                                }
                            }
                        }
                        Row {
                            Layout.alignment: Qt.AlignRight; spacing: 4
                            Text { text: backend.s.stats_less; color: Theme.text3; font.pixelSize: 10; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter }
                            Repeater { model: [0, 0.25, 0.5, 0.75, 1]
                                       Rectangle { width: 11; height: 11; radius: 3; anchors.verticalCenter: parent.verticalCenter
                                                   color: modelData === 0 ? Theme.rowHover : root.wash(Theme.chartSent, modelData) } }
                            Text { text: backend.s.stats_more; color: Theme.text3; font.pixelSize: 10; font.family: Theme.font; anchors.verticalCenter: parent.verticalCenter }
                        }
                    }
                }
                // ---- views per day (channels only)
                Card {
                    id: viewsCard
                    Layout.preferredWidth: 10
                    visible: (root.tt.views || 0) > 0
                    implicitHeight: 250
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 14; spacing: 8
                        RowLayout {
                            Layout.fillWidth: true; spacing: 6
                            Head { text: root.st.weekly ? backend.s.stats_views_week : backend.s.stats_views_day }
                            InfoTip { size: 13; text: backend.s.stats_views_i }
                            Item { Layout.fillWidth: true }
                        }
                        Item {
                            id: vp
                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.topMargin: 6
                            // only the days with views: a day without a post is not «0 views»
                            readonly property var days: (root.st.byDay || []).filter(function (d) { return d.views > 0 })
                            readonly property int axTop: (root.st.viewsAxis || [4, 1])[0]
                            readonly property int step: (root.st.viewsAxis || [4, 1])[1]
                            readonly property real axisW: 40
                            readonly property real pw: width - axisW - 8
                            readonly property real baseH: height - 20
                            property int hover: -1
                            function px(i) { return axisW + (days.length > 1 ? pw * i / (days.length - 1) : pw / 2) }
                            function py(i) { return baseH * (1 - days[i].views / axTop) }
                            Repeater {
                                model: vp.step > 0 ? Math.round(vp.axTop / vp.step) + 1 : 0
                                Item {
                                    readonly property real yy: vp.baseH * (1 - index * vp.step / vp.axTop)
                                    Rectangle { x: vp.axisW; y: parent.yy; width: vp.width - vp.axisW; height: 1; color: index === 0 ? Theme.borderStrong : Theme.chartGrid }
                                    Text { width: vp.axisW - 6; y: parent.yy - height / 2; horizontalAlignment: Text.AlignRight; text: root.num(index * vp.step)
                                           color: Theme.text3; font.pixelSize: 10; font.family: Theme.mono }
                                }
                            }
                            Line { x: vp.axisW; width: vp.pw; height: vp.baseH; c: Theme.chartViews; k: root.grow
                                   vals: vp.days.map(function (d) { return d.views / vp.axTop }) }
                            Repeater {
                                model: vp.days
                                Text { readonly property int every: Math.max(1, Math.ceil(42 / Math.max(1, vp.pw / Math.max(1, vp.days.length - 1))))
                                       visible: index % every === 0; x: Math.max(vp.axisW - 10, Math.min(vp.width - width, vp.px(index) - width / 2)); y: vp.baseH + 5
                                       text: modelData.short; color: Theme.text3; font.pixelSize: 10; font.family: Theme.mono }
                            }
                            // the nearest post under the pointer: a thin line, a dot, the figures
                            Rectangle { visible: vp.hover >= 0; x: vp.hover >= 0 ? vp.px(vp.hover) : 0; width: 1; height: vp.baseH; color: Theme.borderStrong }
                            Rectangle { id: dot; visible: vp.hover >= 0 || vp.days.length === 1; readonly property int at: vp.hover >= 0 ? vp.hover : 0
                                        width: 12; height: 12; radius: 6; color: Theme.chartViews; border.color: Theme.bg; border.width: 2
                                        x: at < vp.days.length ? vp.px(at) - 6 : 0; y: at < vp.days.length ? vp.py(at) - 6 : 0
                                        Tip { shown: vp.hover >= 0 && vp.hover < vp.days.length; delay: 0
                                              text: shown ? vp.days[vp.hover].label + "\n" + Theme.tr("stats_tip_views", [root.num(vp.days[vp.hover].views)]) : "" } }
                            MouseArea { anchors.fill: parent; hoverEnabled: true
                                        onPositionChanged: (m) => vp.hover = vp.days.length < 2 ? 0 : Math.max(0, Math.min(vp.days.length - 1, Math.round((m.x - vp.axisW) / vp.pw * (vp.days.length - 1))))
                                        onExited: vp.hover = -1 }
                            Connections { target: root; function onStChanged() { vp.hover = -1 } }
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
                        Head { text: backend.s.stats_by_chat }
                        Item { Layout.fillWidth: true }
                        Swatch { c: Theme.chartSent; label: backend.s.stats_legend_sent }
                        Swatch { c: Theme.chartError; label: backend.s.stats_legend_errors }
                    }
                    Repeater {
                        model: root.allChats ? (root.st.byChat || []) : (root.st.byChat || []).slice(0, root.chatsShown)
                        Item {
                            id: chRow
                            readonly property var c: modelData
                            readonly property real full: Math.max(1, root.st.maxChat || 1)
                            Layout.fillWidth: true; implicitHeight: Math.round(28 * Theme.grow)
                            Rectangle { anchors.fill: parent; color: rma.containsMouse ? Theme.rowHover : "transparent"; radius: Theme.radiusSmall }
                            Avatar { id: av; x: 6; size: 20; anchors.verticalCenter: parent.verticalCenter; source: chRow.c.avatar || ""; initials: chRow.c.initials || "?"
                                     color: chRow.c.color || "#4A5568"; dim: !chRow.c.enabled }
                            Text { id: nm; anchors.left: av.right; anchors.leftMargin: 8; width: Math.min(190, chRow.width * 0.3); anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight
                                   text: chRow.c.title; color: chRow.c.enabled ? Theme.text : Theme.text2
                                   font.pixelSize: Theme.fs; font.family: Theme.font }
                            Item {
                                id: track
                                anchors.left: nm.right; anchors.leftMargin: 10; anchors.right: fig.left; anchors.rightMargin: 10
                                height: Math.round(12 * Theme.grow); anchors.verticalCenter: parent.verticalCenter
                                Rectangle { // published, square at the baseline
                                    id: sBar
                                    width: track.width * chRow.c.sent / chRow.full * root.part(index, root.chatsShown); height: parent.height
                                    visible: width > 0; color: Theme.chartSent
                                    radius: chRow.c.errors > 0 ? 0 : Math.min(4, height / 2)
                                    Rectangle { visible: parent.radius > 0; width: Math.min(parent.width, 4); height: parent.height; color: parent.color }
                                }
                                Rectangle { // errors after a 2 px gap, rounded end
                                    x: sBar.visible ? sBar.width + 2 : 0
                                    width: Math.max(2, track.width * chRow.c.errors / chRow.full * root.part(index, root.chatsShown) - (sBar.visible ? 2 : 0)); height: parent.height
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
                    Btn { visible: (root.st.byChat || []).length > root.chatsShown; kind: "ghost"; onClicked: root.allChats = !root.allChats
                          text: root.allChats ? backend.s.stats_few_rows : Theme.tr("stats_all_rows", [(root.st.byChat || []).length]) }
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
                    Head { text: backend.s.stats_problems }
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
        }
    }
}
