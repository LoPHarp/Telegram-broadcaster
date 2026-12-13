import QtQuick
import QtQuick.Layouts

// Step 1 «Объявление»: the announcements in use and templates | editor | preview. Shared by the Pult, Planner and Messenger layouts.
RowLayout {
    id: root
    property var act
    property bool showLibrary: true
    property alias editor: editorArea
    spacing: 14
    AdLibrary { visible: root.showLibrary; Layout.fillHeight: true; Layout.preferredWidth: 224; act: root.act }
    Card {
        Layout.fillWidth: true; Layout.fillHeight: true; clip: true
        EditorArea {
            id: editorArea
            anchors.fill: parent; anchors.margins: 1
            onRevertRequested: root.act.revertGeneral()
            onRemoveVariantRequested: (i) => root.act.removeVariant(i)
            onTemplatesRequested: root.act.templates(false)
        }
    }
    Card {
        Layout.fillHeight: true; Layout.preferredWidth: Math.max(270, Math.min(340, root.width * 0.26)); clip: true
        PreviewPane { anchors.fill: parent; anchors.margins: 1 }
    }
}
