pragma Singleton
import QtQuick

// Strict IDE-like palette (docs/REDESIGN_UI.md §1); since 1.3 with a blue tint instead of plain grey.
QtObject {
    // dark (default) / light / system (follows the OS colour scheme, Qt 6.5+)
    property string themeName: "dark"
    readonly property bool light: themeName === "light"
                                  || (themeName === "system" && Qt.styleHints.colorScheme === Qt.ColorScheme.Light)
    readonly property color bg: light ? "#FFFFFF" : "#161A23"
    readonly property color gap: light ? "#DDE4EF" : "#0E1118"          // background between the framed panels
    readonly property color islandBorder: light ? "#C9D3E3" : "#323A4C"
    readonly property color panel: light ? "#F5F8FD" : "#1F2531"
    readonly property color panelHeader: light ? "#E9F0FA" : "#1A1F2A"
    readonly property color line: light ? "#D9E1EE" : "#141821"
    readonly property color lineInner: light ? "#E4EAF4" : "#2A3242"
    readonly property color border: light ? "#CDD6E5" : "#343D50"
    readonly property color borderStrong: light ? "#B6C2D6" : "#465370"
    readonly property color text: light ? "#1A2130" : "#E6EAF2"
    readonly property color textMenu: light ? "#26303F" : "#CDD4E0"
    readonly property color text2: light ? "#556074" : "#9CA7BB"
    readonly property color text3: light ? "#828DA1" : "#6F7B94"
    property color accent: "#2F6BEB"
    readonly property color accentSoft: Qt.rgba(accent.r, accent.g, accent.b, light ? 0.24 : 0.4)
    readonly property color accentText: "white"            // text and icons on a solid accent background
    readonly property color selText: light ? text : "white" // text of a selected row (on accentSoft)
    readonly property color selSub: light ? "#3E4A59" : "#D3DEEE"
    readonly property color info: light ? "#1F63C9" : "#6FA8FF"
    readonly property color infoLight: light ? "#174E9F" : "#A3C7FF"
    readonly property color ok: light ? "#1D8A52" : "#5FD39A"
    readonly property color warn: light ? "#A56C00" : "#F2C25C"
    readonly property color warnBorder: light ? "#E8CD8A" : "#73602C"
    readonly property color error: light ? "#D6303F" : "#F2646F"
    readonly property color errorText: light ? "#BC2636" : "#F5929A"
    readonly property color errorBadgeBg: light ? "#FDE0E3" : "#5E2831"
    readonly property color errorBadgeText: light ? "#B02030" : "#F8A9B0"
    readonly property color sent: light ? "#68748A" : "#8894AB"
    readonly property color cycleWindow: light ? "#DDE8FB" : "#243150"
    readonly property color outMonth: light ? "#D3DAE6" : "#0B0E14"   // days of another month: clearly not this one
    readonly property color hover: light ? "#E3EBF8" : "#2B3445"
    readonly property color rowHover: light ? "#EDF3FC" : "#1B212C"
    readonly property color dashed: light ? "#A3B0C6" : "#4C5973"
    // charts (validated with the dataviz checker on both panel surfaces: band, chroma, CVD, contrast)
    readonly property color chartSent: light ? "#257DE0" : "#338CED"
    readonly property color chartError: "#DC3C3D"
    readonly property color chartViews: light ? "#7A52DB" : "#9A7BF0"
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
    property bool hidpi: false     // the screen shows more than one dot per pixel
    // the software renderer does not clip line icons (Shape) in a scrolled list: a layer cuts them at the edge, but on
    // a high-density screen it draws such a layer black, and there an icon past the edge is the lesser evil
    readonly property bool softLayer: !shaders && !hidpi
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
