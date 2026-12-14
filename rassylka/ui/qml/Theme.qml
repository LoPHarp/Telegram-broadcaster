pragma Singleton
import QtQuick

// Strict IDE-like palette (docs/REDESIGN_UI.md §1).
QtObject {
    // dark (default) / light / system (follows the OS colour scheme, Qt 6.5+)
    property string themeName: "dark"
    readonly property bool light: themeName === "light"
                                  || (themeName === "system" && Qt.styleHints.colorScheme === Qt.ColorScheme.Light)
    readonly property color bg: light ? "#FFFFFF" : "#1E1F22"
    readonly property color gap: light ? "#E4E6EA" : "#141517"          // background between the framed panels
    readonly property color islandBorder: light ? "#D0D3D9" : "#3C3F45"
    readonly property color panel: light ? "#F7F8FA" : "#2B2D30"
    readonly property color panelHeader: light ? "#EEF0F3" : "#25272A"
    readonly property color line: light ? "#DFE1E5" : "#1E1F22"
    readonly property color lineInner: light ? "#E8EAEE" : "#313337"
    readonly property color border: light ? "#D3D6DC" : "#393B40"
    readonly property color borderStrong: light ? "#C0C4CB" : "#43454A"
    readonly property color text: light ? "#1E2228" : "#DFE1E5"
    readonly property color textMenu: light ? "#2A2E35" : "#C9CCD2"
    readonly property color text2: light ? "#5C616A" : "#9DA0A8"
    readonly property color text3: light ? "#8D929A" : "#6F737A"
    property color accent: "#5A6B7D"
    readonly property color accentSoft: Qt.rgba(accent.r, accent.g, accent.b, light ? 0.24 : 0.4)
    readonly property color accentText: "white"            // text and icons on a solid accent background
    readonly property color selText: light ? text : "white" // text of a selected row (on accentSoft)
    readonly property color selSub: light ? "#3E4A59" : "#D3DEEE"
    readonly property color info: light ? "#2C66B0" : "#7EA6D8"
    readonly property color infoLight: light ? "#1D4F8F" : "#A6C3E8"
    readonly property color ok: light ? "#2C8A55" : "#6FBF8E"
    readonly property color warn: light ? "#A87512" : "#D9B45A"
    readonly property color warnBorder: light ? "#E3CC93" : "#6B5A2E"
    readonly property color error: light ? "#D23F4C" : "#E06C75"
    readonly property color errorText: light ? "#BC3440" : "#E88B92"
    readonly property color errorBadgeBg: light ? "#FBE1E4" : "#5C2B30"
    readonly property color errorBadgeText: light ? "#B02C37" : "#F0A3A9"
    readonly property color sent: light ? "#6B7079" : "#8A8E96"
    readonly property color cycleWindow: light ? "#E3EAF4" : "#2F3440"
    readonly property color outMonth: light ? "#D6D9DE" : "#060607"   // days of another month: clearly not this one
    readonly property color hover: light ? "#E9EBEF" : "#35373B"
    readonly property color rowHover: light ? "#F0F2F5" : "#24262A"
    readonly property color dashed: light ? "#AEB3BB" : "#4E5157"
    // charts (validated with the dataviz checker on both panel surfaces: band, chroma, CVD, contrast)
    readonly property color chartSent: light ? "#257DE0" : "#338CED"
    readonly property color chartError: "#DC3C3D"
    readonly property color chartDim: light ? "#B9BEC6" : "#4A4E55"   // de-emphasised columns
    readonly property color chartGrid: lineInner
    // the preview looks like Telegram in its own day / night theme
    readonly property color tgBg: light ? "#DCE5EC" : "#0E1621"
    readonly property color tgBubble: light ? "#FFFFFF" : "#182533"
    readonly property color tgText: light ? "#111418" : "#E9EDF2"
    readonly property color tgLink: light ? "#168ACD" : "#6AB3F3"
    readonly property color tgTime: light ? "#8D9BA8" : "#8A9BAB"

    // names kept for the few effects that predate the redesign
    readonly property color red: error
    readonly property color blue: info
    readonly property color yellow: warn
    readonly property color steelA: textMenu

    readonly property int radius: 3
    readonly property int radiusSmall: 2
    // text size (Настройки → Внешний вид) and density; the whole-window zoom is separate (Ctrl+wheel)
    property real fontScale: 1.0
    property bool compact: false
    readonly property int fs: Math.round(12 * fontScale)
    readonly property int fsSmall: Math.round(11 * fontScale)
    readonly property int fsText: Math.round(13 * fontScale)
    readonly property real grow: Math.max(1, fontScale)          // rows grow with bigger text, never shrink below
    readonly property int ctlH: Math.round((compact ? 22 : 24) * grow)       // buttons, fields, menu items
    readonly property int rowH: Math.round((compact ? 21 : 25) * grow)       // journal and table rows
    readonly property int listRowH: Math.round((compact ? 30 : 36) * grow)   // chats in the list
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
