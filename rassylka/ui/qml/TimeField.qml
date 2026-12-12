import QtQuick
import QtQuick.Controls

// HH:MM field; commits on Enter / focus loss.
Field {
    id: tf
    property string value: "00:00"
    property bool allowEmpty: false   // an empty field commits "" (e.g. «как обычно» for one picked day)
    property string emptyText: ""
    signal committed(string v)
    center: true
    monoFont: true
    implicitWidth: 56
    color: allowEmpty && value === "" && !activeFocus ? "transparent" : Theme.text
    leftPadding: 4; rightPadding: 4
    text: value
    inputMask: "99:99"
    onValueChanged: text = value
    function commit() {
        if (allowEmpty && text.replace(/[\s:_]/g, "") === "") {
            if (value !== "") committed("")
            return
        }
        var m = /^(\d{1,2}):(\d{2})$/.exec(text.trim())
        if (m && +m[1] < 24 && +m[2] < 60) {
            var v = ("0" + (+m[1])).slice(-2) + ":" + m[2]
            if (v !== value) committed(v)
            else text = value
        } else text = value
    }
    onEditingFinished: commit()
    Text {
        visible: tf.allowEmpty && tf.value === "" && !tf.activeFocus
        anchors.fill: parent; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        text: tf.emptyText; color: Theme.text3; font.pixelSize: Theme.fsSmall; font.family: Theme.font
    }
}
