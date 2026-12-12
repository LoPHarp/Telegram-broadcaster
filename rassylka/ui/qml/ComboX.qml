import QtQuick
import QtQuick.Controls

ComboBox {
    id: cb
    property real fontSize: Theme.fs
    property bool bare: false          // journal header: text + chevron, no frame
    implicitHeight: Theme.ctlH
    // bare: as wide as the current text (journal filters)
    implicitWidth: bare ? Math.min(240, Math.ceil(txtM.advanceWidth) + leftPadding + rightPadding + 34) : 140
    TextMetrics { id: txtM; text: cb.displayText; font: cb.font }
    font.pixelSize: fontSize; font.family: Theme.font
    // list models expose roles; a Python list of dicts arrives as modelData objects; never undefined
    function itemText(md, m) {
        var v
        if (!textRole) v = md
        else if (md && typeof md === "object" && md[textRole] !== undefined) v = md[textRole]
        else if (m && m[textRole] !== undefined) v = m[textRole]
        return v === undefined || v === null ? "" : String(v)
    }
    delegate: ItemDelegate {
        width: Math.max(cb.width, 180)
        height: 26
        topPadding: 0; bottomPadding: 0; leftPadding: 8; rightPadding: 8
        highlighted: cb.highlightedIndex === index
        contentItem: Text { text: cb.itemText(modelData, model)
                            color: index === cb.currentIndex ? Theme.selText : Theme.text
                            font.pixelSize: cb.fontSize; font.family: Theme.font; verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight; leftPadding: 2 }
        background: Rectangle { color: highlighted ? Theme.accentSoft : "transparent"; radius: Theme.radiusSmall }
    }
    indicator: Icon { name: "down"; size: 10; stroke: 2.6; x: cb.width - width - 8; anchors.verticalCenter: parent.verticalCenter
                      color: Theme.text2 }
    contentItem: Text { leftPadding: cb.bare ? 10 : 8; rightPadding: 22; text: cb.displayText
                        color: cb.bare ? (cb.hovered ? Theme.text : Theme.text2) : Theme.text; font: cb.font
                        verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
    background: Rectangle { radius: Theme.radius; color: cb.bare ? (cb.hovered ? Theme.hover : "transparent") : Theme.bg
                            border.width: cb.bare ? 0 : 1
                            border.color: cb.popup.visible ? Theme.accent : Theme.border }
    popup: Popup {
        y: cb.height + 2; width: Math.max(cb.width, 180); padding: 3
        scale: Theme.zoom; transformOrigin: Popup.TopLeft
        implicitHeight: Math.min(contentItem.implicitHeight + 6, 320)
        contentItem: ListView { clip: true; implicitHeight: contentHeight; model: cb.popup.visible ? cb.delegateModel : null
                                currentIndex: cb.highlightedIndex; ScrollIndicator.vertical: ScrollIndicator {} }
        background: Rectangle { color: Theme.panel; radius: Theme.radius; border.color: Theme.borderStrong }
    }
}
