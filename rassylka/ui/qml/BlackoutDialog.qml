import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Запретные дни» picked in a month calendar: click marks/unmarks a day, Shift+click marks every day in a row.
ModalPopup {
    id: d
    width: 520
    property var picked: ({})          // "YYYY-MM-DD" → true
    property date month: new Date()
    property string anchorIso: ""
    readonly property int count: Object.keys(picked).length

    function iso(dt) { return dt.getFullYear() + "-" + ("0" + (dt.getMonth() + 1)).slice(-2) + "-" + ("0" + dt.getDate()).slice(-2) }
    function fromIso(s) { var p = s.split("-"); return new Date(+p[0], +p[1] - 1, +p[2]) }
    function today() { var t = new Date(); return new Date(t.getFullYear(), t.getMonth(), t.getDate()) }

    function ask() {
        var p = {}
        var list = backend.settings.blackoutDays || []
        for (var i = 0; i < list.length; ++i) p[list[i]] = true
        picked = p
        var t = today()
        month = new Date(t.getFullYear(), t.getMonth(), 1)
        anchorIso = ""
        open()
    }
    function shift(k) { month = new Date(month.getFullYear(), month.getMonth() + k, 1) }
    readonly property var cells: {
        var first = new Date(month.getFullYear(), month.getMonth(), 1)
        var start = new Date(first); start.setDate(1 - ((first.getDay() + 6) % 7))
        var out = []
        for (var i = 0; i < 42; ++i) { var c = new Date(start); c.setDate(start.getDate() + i); out.push(c) }
        return out
    }
    function click(dt, shiftKey) {
        var key = iso(dt)
        var p = Object.assign({}, picked)
        if (shiftKey && anchorIso !== "") {
            var a = fromIso(anchorIso), b = new Date(dt)
            if (b < a) { var t = a; a = b; b = t }
            var t0 = today()
            for (var c = new Date(a); c <= b; c.setDate(c.getDate() + 1))
                if (c >= t0) p[iso(c)] = true
        } else if (p[key]) delete p[key]
        else p[key] = true
        anchorIso = key
        picked = p
    }

    contentItem: ColumnLayout {
        spacing: 12
        RowLayout {
            Layout.fillWidth: true; Layout.leftMargin: 18; Layout.rightMargin: 12; Layout.topMargin: 14
            Text { text: backend.s.sett_blackout; color: Theme.text; font.pixelSize: 15; font.weight: Font.DemiBold
                   font.family: Theme.font; Layout.fillWidth: true }
            IconBtn { icon: "left"; size: 28; iconSize: 14; onClicked: d.shift(-1) }
            Text { text: backend.s.months.split(",")[d.month.getMonth()] + " " + d.month.getFullYear()
                   color: Theme.text; font.pixelSize: 14; font.family: Theme.font
                   horizontalAlignment: Text.AlignHCenter; Layout.preferredWidth: 130 }
            IconBtn { icon: "right"; size: 28; iconSize: 14; onClicked: d.shift(1) }
        }
        Text { Layout.fillWidth: true; Layout.leftMargin: 18; Layout.rightMargin: 18; wrapMode: Text.WordWrap
               text: backend.s.blackout_cal_hint; color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
        Row {
            Layout.leftMargin: 18
            Repeater {
                model: backend.s.wd_short.split(",")
                Text { width: (d.width - 36) / 7; horizontalAlignment: Text.AlignHCenter; text: modelData
                       color: index >= 5 ? Theme.text2 : Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            }
        }
        Grid {
            id: grid
            Layout.leftMargin: 18
            columns: 7
            Repeater {
                model: d.cells
                Item {
                    id: cell
                    readonly property string key: d.iso(modelData)
                    readonly property bool past: modelData < d.today()
                    readonly property bool on: d.picked[key] === true
                    readonly property bool inMonth: modelData.getMonth() === d.month.getMonth()
                    width: (d.width - 36) / 7; height: 44
                    Rectangle {
                        anchors.fill: parent; anchors.margins: 3; radius: Theme.radius
                        opacity: cell.inMonth ? 1 : 0.45
                        color: cell.on ? Qt.rgba(Theme.error.r, Theme.error.g, Theme.error.b, 0.35)
                             : cm.containsMouse && !cell.past ? Theme.hover : "transparent"
                        border.width: cell.on ? 2 : 1.5
                        border.color: cell.on ? Theme.errorText : cell.past ? Theme.lineInner : Theme.borderStrong
                        Text { anchors.centerIn: parent; text: modelData.getDate()
                               color: cell.past ? Theme.text3 : Theme.text; font.pixelSize: 14; font.family: Theme.font
                               font.strikeout: cell.on }
                    }
                    MouseArea {
                        id: cm; anchors.fill: parent; hoverEnabled: true
                        cursorShape: cell.past ? Qt.ArrowCursor : Qt.PointingHandCursor
                        onClicked: (m) => { if (!cell.past) d.click(modelData, (m.modifiers & Qt.ShiftModifier) !== 0) }
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true; Layout.leftMargin: 18; Layout.rightMargin: 18; Layout.bottomMargin: 16
            spacing: 8
            Text { text: Theme.tr("blackout_cal_n", [d.count]); color: Theme.text2; font.pixelSize: Theme.fs; font.family: Theme.font }
            Btn { kind: "ghost"; implicitHeight: 28; text: backend.s.picked_clear; visible: d.count > 0; onClicked: d.picked = ({}) }
            Item { Layout.fillWidth: true }
            Btn { text: backend.s.cancel; onClicked: d.close() }
            Btn { kind: "primary"; text: backend.s.save
                  onClicked: { backend.setBlackoutDays(Object.keys(d.picked)); d.close() } }
        }
    }
}
