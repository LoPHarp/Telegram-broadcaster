import QtQuick
import QtQuick.Effects

// Screen switch: the old one blurs and fades, the new one comes from blur into focus (п.14.2).
Item {
    id: h
    property bool active: false
    property bool forceVisible: false
    property bool skipAnim: false
    property real k: active ? 1 : 0
    Behavior on k { enabled: !h.skipAnim; NumberAnimation { duration: Theme.d(220); easing.type: Easing.InOutQuad } }
    opacity: forceVisible ? 1 : k
    visible: opacity > 0.001
    enabled: active
    layer.enabled: Theme.fx && k > 0.001 && k < 0.999
    layer.effect: MultiEffect { blurEnabled: true; blurMax: 48; blur: 1 - h.k }
}
