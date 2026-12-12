pragma Singleton
import QtQuick

// Strict IDE-like palette (docs/REDESIGN_UI.md §1).
QtObject {
    readonly property color bg: "#1E1F22"
    readonly property color gap: "#141517"          // background between the framed panels
    readonly property color islandBorder: "#3C3F45"
    readonly property color panel: "#2B2D30"
    readonly property color panelHeader: "#25272A"
    readonly property color line: "#1E1F22"
    readonly property color lineInner: "#313337"
    readonly property color border: "#393B40"
    readonly property color borderStrong: "#43454A"
    readonly property color text: "#DFE1E5"
    readonly property color textMenu: "#C9CCD2"
    readonly property color text2: "#9DA0A8"
    readonly property color text3: "#6F737A"
    property color accent: "#5A6B7D"
    readonly property color accentSoft: Qt.rgba(accent.r, accent.g, accent.b, 0.4)
    readonly property color info: "#7EA6D8"
    readonly property color infoLight: "#A6C3E8"
    readonly property color ok: "#6FBF8E"
    readonly property color warn: "#D9B45A"
    readonly property color warnBorder: "#6B5A2E"
    readonly property color error: "#E06C75"
    readonly property color errorText: "#E88B92"
    readonly property color errorBadgeBg: "#5C2B30"
    readonly property color errorBadgeText: "#F0A3A9"
    readonly property color sent: "#8A8E96"
    readonly property color cycleWindow: "#2F3440"
    readonly property color hover: "#35373B"
    readonly property color tgBg: "#0E1621"
    readonly property color tgBubble: "#182533"
    readonly property color tgText: "#E9EDF2"
    readonly property color tgLink: "#6AB3F3"
    readonly property color tgTime: "#8A9BAB"

    // names kept for the few effects that predate the redesign
    readonly property color red: error
    readonly property color blue: info
    readonly property color yellow: warn
    readonly property color steelA: textMenu

    readonly property int radius: 3
    readonly property int radiusSmall: 2
    readonly property int fs: 12
    readonly property int fsSmall: 11
    readonly property int fsText: 13
    property real zoom: 1.0       // the whole window is scaled (Ctrl+wheel); popups scale themselves
    property string font: "sans-serif"
    property string mono: "monospace"
    property bool autoSimple: false
    property bool shaders: true   // false on the software renderer → no MultiEffect anywhere
    property string animSetting: "full"

    // п.14.3: full / simple / off; software renderer or "reduce motion" downgrade full → simple
    readonly property string animLevel: animSetting === "full" && autoSimple ? "simple" : animSetting
    readonly property bool fx: animLevel === "full" && shaders
    readonly property bool anim: animLevel !== "off"
    function d(ms) { return anim ? ms : 0 }
    property var strings: ({})
    function tr(key, args) {
        var s = strings[key]
        if (s === undefined) return key
        if (args) for (var i = 0; i < args.length; ++i) s = s.split("{" + i + "}").join(String(args[i]))
        return s
    }
    // Russian plural: 1 ошибка, 2 ошибки, 5 ошибок (EN strings make 2 and 5 equal)
    function plural(base, n) {
        var m10 = n % 10, m100 = n % 100
        var k = m10 === 1 && m100 !== 11 ? "_1" : (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) ? "_2" : "_5"
        return tr(base + k, [n])
    }
}
