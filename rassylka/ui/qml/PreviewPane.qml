import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// «Превью · как в Telegram» (п.7.2): album + caption, or album then a separate reply bubble.
Rectangle {
    id: root
    readonly property var ed: backend.editor
    readonly property var media: ed.media || []
    readonly property var docs: ed.docs || []
    readonly property bool caption: ed.caption === true
    readonly property string html: ed.previewHtml || ""
    color: Theme.tgBg

    component BodyText: Text {
        width: parent.width; leftPadding: 11; rightPadding: 11; topPadding: 8; bottomPadding: 2
        text: root.html; textFormat: Text.RichText; wrapMode: Text.Wrap
        color: Theme.tgText; linkColor: Theme.tgLink; font.pixelSize: Theme.fsText; font.family: Theme.font
        lineHeight: 19; lineHeightMode: Text.FixedHeight
        onLinkActivated: (l) => backend.openLink(l)
    }

    Rectangle {
        id: head
        width: parent.width; height: 26; color: Theme.panel
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
        Text { x: 12; anchors.verticalCenter: parent.verticalCenter; text: backend.s.preview; color: Theme.text
               font.pixelSize: Theme.fs; font.weight: Font.DemiBold; font.family: Theme.font }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
            spacing: 6
            Text { anchors.verticalCenter: parent.verticalCenter
                   text: root.ed.spin ? Theme.tr("spin_combos", [root.ed.combos])
                       : (root.ed.variants || 1) > 1 ? Theme.tr("variant_n", [(root.ed.variant || 0) + 1]) : backend.s.preview_like_tg
                   color: Theme.text2; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
            IconBtn { visible: root.ed.spin === true || root.ed.pick > 0; icon: "dice"; size: 20; iconSize: 12; tip: backend.s.preview_reshuffle
                      onClicked: backend.reshufflePreview() }
        }
    }
    Flickable {
        id: fl
        anchors.top: head.bottom; anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
        anchors.margins: 14; anchors.bottomMargin: 0
        contentHeight: col.height + 14
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { width: 6 }
        Column {
            id: col
            width: Math.min(fl.width, 420)
            spacing: 6
            Text {
                visible: root.ed.previewEmpty === true
                width: parent.width; wrapMode: Text.WordWrap
                text: backend.s.preview_empty; color: Theme.tgTime; font.pixelSize: Theme.fs; font.family: Theme.font
            }
            Bubble {
                visible: root.media.length > 0
                width: parent.width
                Album { width: parent.width; items: root.media }
                BodyText { visible: root.caption && root.html !== "" }
                time: root.ed.time || ""
            }
            Bubble {
                visible: root.docs.length > 0
                width: parent.width
                Item { width: 1; height: 6 }
                Repeater {
                    model: root.docs
                    delegate: Row {
                        x: 11; spacing: 10; height: 46
                        Rectangle { width: 38; height: 38; radius: 19; color: "#2B5278"; anchors.verticalCenter: parent.verticalCenter
                                    Icon { anchors.centerIn: parent; name: "file"; size: 18; color: "white" } }
                        Column { anchors.verticalCenter: parent.verticalCenter; spacing: 2
                            Text { text: modelData.name; color: Theme.tgText; font.pixelSize: Theme.fsText; font.family: Theme.font
                                   width: col.width - 80; elide: Text.ElideMiddle }
                            Text { text: modelData.size; color: Theme.tgTime; font.pixelSize: Theme.fsSmall; font.family: Theme.font } }
                    }
                }
                BodyText { visible: root.caption && root.media.length === 0 && root.html !== "" }
                time: root.ed.time || ""
            }
            Bubble {
                visible: root.html !== "" && (!root.caption || (root.media.length === 0 && root.docs.length === 0))
                width: parent.width
                Item {
                    visible: root.media.length + root.docs.length > 0
                    width: parent.width; height: 44
                    Rectangle { x: 11; y: 8; width: 2; height: 34; color: Theme.tgLink }
                    MediaTile { id: q; visible: root.media.length > 0; x: 19; y: 8; width: 34; height: 34; r: 2; att: root.media[0] || ({}) }
                    Text {
                        x: root.media.length > 0 ? 61 : 19; anchors.verticalCenter: q.verticalCenter
                        text: root.media.length > 1 ? backend.s.preview_album
                              : root.media.length === 1 ? (root.media[0].kind === "video" ? backend.s.preview_video : backend.s.preview_photo)
                              : backend.s.preview_file
                        color: Theme.tgTime; font.pixelSize: Theme.fs; font.family: Theme.font
                    }
                }
                BodyText { }
                time: root.ed.time || ""
                ticks: true
            }
        }
    }
}
