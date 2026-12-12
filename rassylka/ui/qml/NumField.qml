import QtQuick
import QtQuick.Controls

Field {
    id: nf
    property int value: 0
    property int from: 0
    property int to: 999
    signal committed(int v)
    center: true
    monoFont: true
    implicitWidth: 48
    leftPadding: 4; rightPadding: 4
    text: String(value)
    onValueChanged: text = String(value)
    validator: IntValidator { bottom: 0; top: nf.to }
    onEditingFinished: {
        var v = parseInt(text)
        if (isNaN(v)) { text = String(value); return }
        v = Math.max(from, Math.min(to, v))
        text = String(v)
        if (v !== value) committed(v)
    }
}
