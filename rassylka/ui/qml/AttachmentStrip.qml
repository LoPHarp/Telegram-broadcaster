import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

// 92 px strip under the editor: 96×68 thumbnails, «Добавить», summary on the right.
// Drag & drop from the OS, reorder by dragging, remove on hover (п.7.1).
Rectangle {
    id: root
    readonly property var atts: backend.editor.atts || []
    property bool readOnly: false     // «как в варианте N»: the pictures are shown, changed only in that variant
    property int dragFrom: -1
    property int dragTo: -1
    color: Theme.panel
    Rectangle { width: parent.width; height: 1; color: Theme.lineInner; z: 2 }

    readonly property string summary: {
        var p = 0, v = 0, d = 0
        for (var i = 0; i < atts.length; ++i) {
            if (atts[i].kind === "photo") p++
            else if (atts[i].kind === "video") v++
            else d++
        }
        var parts = []
        if (p) parts.push(Theme.tr("att_photos", [p]))
        if (v) parts.push(Theme.tr("att_videos", [v]))
        if (d) parts.push(Theme.tr("att_docs", [d]))
        if (backend.editor.pick > 0) parts.push(Theme.tr("pick_badge", [backend.editor.pick, p + v]))
        else if (p + v > 1) parts.push(backend.s.att_album)
        return parts.join(" · ")
    }

    FileDialog { id: fd; fileMode: FileDialog.OpenFiles; onAccepted: backend.addFiles(selectedFiles) }
    DropArea {
        id: drop
        anchors.fill: parent
        enabled: !root.readOnly
        keys: ["text/uri-list"]
        onDropped: (d) => { if (d.hasUrls) { backend.addFiles(d.urls); d.acceptProposedAction() } }
    }
    Rectangle { anchors.fill: parent; color: Theme.accentSoft; border.color: Theme.accent; visible: drop.containsDrag; z: 5
                Text { anchors.centerIn: parent; text: backend.s.drop_here; color: "white"; font.pixelSize: Theme.fs; font.family: Theme.font } }

    ListView {
        id: strip
        anchors.left: parent.left; anchors.leftMargin: 12
        anchors.right: addBox.visible ? addBox.left : (sum.visible ? sum.left : parent.right); anchors.rightMargin: 10
        anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: -3
        height: 68
        orientation: ListView.Horizontal
        spacing: 8
        clip: true
        model: root.atts
        interactive: contentWidth > width
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.horizontal: ScrollBar { id: hbar; policy: strip.contentWidth > strip.width ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
                                          height: 6; padding: 0 }
        // колесо мыши прокручивает полосу в сторону (иначе дальше последней плитки не добраться)
        WheelHandler {
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onWheel: (e) => {
                var d = Math.abs(e.angleDelta.x) > Math.abs(e.angleDelta.y) ? e.angleDelta.x : e.angleDelta.y
                strip.contentX = Math.max(0, Math.min(strip.contentWidth - strip.width, strip.contentX - d))
            }
        }
        delegate: Item {
            id: tile
            width: 96; height: 68
            property int idx: index
            Item {
                id: body
                width: tile.width; height: tile.height
                Drag.active: dh.active
                Drag.keys: ["att"]
                Drag.hotSpot.x: width / 2; Drag.hotSpot.y: height / 2
                states: State { when: dh.active; ParentChange { target: body; parent: root }
                                PropertyChanges { target: body; z: 10; opacity: 0.85 } }
                MediaTile { anchors.fill: parent; att: modelData; r: Theme.radiusSmall; visible: modelData.kind !== "document" }
                Rectangle {
                    visible: modelData.kind === "document"; anchors.fill: parent; radius: Theme.radiusSmall
                    color: Theme.bg; border.color: Theme.border
                    Column { anchors.centerIn: parent; spacing: 4; width: parent.width - 12
                        Icon { name: "file"; size: 18; anchors.horizontalCenter: parent.horizontalCenter; color: Theme.info }
                        Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: modelData.name; color: Theme.text
                               elide: Text.ElideMiddle; font.pixelSize: Theme.fsSmall; font.family: Theme.font }
                        Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: modelData.size; color: Theme.text2
                               font.pixelSize: 10; font.family: Theme.mono } }
                }
                Rectangle {  // the file was deleted from the program's folder: sending this post would fail
                    anchors.fill: parent; radius: Theme.radiusSmall; visible: !!modelData.missing
                    color: "#D92B1D20"; border.color: Theme.error
                    Column { anchors.centerIn: parent; spacing: 3; width: parent.width - 10
                        Icon { name: "warn"; size: 16; anchors.horizontalCenter: parent.horizontalCenter; color: Theme.errorText }
                        Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: backend.s.att_missing
                               color: Theme.errorText; wrapMode: Text.WordWrap; font.pixelSize: 10; font.family: Theme.font } }
                    MouseArea { id: missMa; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
                    Tip { text: backend.s.att_missing_tip; shown: missMa.containsMouse }
                }
                Rectangle { anchors.fill: parent; radius: Theme.radiusSmall; color: "transparent"; border.color: Theme.text2
                            visible: hov.hovered }
                Rectangle {
                    width: 18; height: 18; radius: Theme.radiusSmall; color: "#CC1E1F22"; border.color: Theme.borderStrong
                    anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 3
                    visible: hov.hovered && !root.readOnly
                    Icon { anchors.centerIn: parent; name: "close"; size: 11; stroke: 2.2; color: "white" }
                    MouseArea { id: rmMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: backend.removeAttachment(modelData.id) }
                    Tip { text: backend.s.remove; shown: rmMa.containsMouse }
                }
                HoverHandler { id: hov }
                DragHandler {
                    id: dh
                    enabled: !root.readOnly
                    onActiveChanged: {
                        if (active) { root.dragFrom = tile.idx; root.dragTo = tile.idx }
                        else {
                            if (root.dragTo >= 0 && root.dragTo !== root.dragFrom) backend.moveAttachment(root.dragFrom, root.dragTo)
                            root.dragFrom = -1
                        }
                    }
                }
            }
            DropArea { anchors.fill: parent; keys: ["att"]; onEntered: root.dragTo = tile.idx }
            Rectangle { visible: root.dragFrom >= 0 && root.dragTo === tile.idx && root.dragFrom !== tile.idx
                        width: 2; height: parent.height; x: root.dragTo < root.dragFrom ? -5 : parent.width + 3; color: Theme.accent }
        }
    }
    // «Добавить» стоит на месте и не прокручивается: до неё всегда можно дотянуться
    Item {
        id: addBox
        visible: !root.readOnly
        width: visible ? 96 : 0; height: 68
        anchors.right: sum.visible ? sum.left : parent.right; anchors.rightMargin: sum.visible ? 14 : 12
        anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: -3
        DashedBox {
            anchors.fill: parent; r: Theme.radiusSmall
            color: addMa.containsMouse ? Theme.text2 : Theme.dashed
            Column {
                anchors.centerIn: parent; spacing: 4
                Icon { name: "plus"; size: 14; stroke: 2; anchors.horizontalCenter: parent.horizontalCenter
                       color: addMa.containsMouse ? Theme.text : Theme.text2 }
                Text { text: backend.s.add_short; color: addMa.containsMouse ? Theme.text : Theme.text2
                       font.pixelSize: Theme.fsSmall; font.family: Theme.font; anchors.horizontalCenter: parent.horizontalCenter }
            }
            MouseArea { id: addMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: fd.open() }
        }
    }
    Text {
        id: sum
        visible: root.width > 520
        anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
        text: backend.editor.missing ? Theme.tr("att_missing_n", [backend.editor.missing]) : root.summary
        color: backend.editor.missing ? Theme.errorText : Theme.text2
        font.pixelSize: Theme.fsSmall; font.family: Theme.font
    }
}
