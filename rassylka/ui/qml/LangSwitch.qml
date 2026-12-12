import QtQuick

Row {
    spacing: 0
    property real fontSize: Theme.fsSmall
    Repeater {
        model: ["ru", "en"]
        delegate: Row {
            Text { visible: index > 0; text: " / "; color: Theme.text2; font.pixelSize: fontSize; font.family: Theme.font }
            Text {
                text: modelData.toUpperCase()
                color: backend.lang === modelData ? Theme.text : (ma.containsMouse ? Theme.textMenu : Theme.text2)
                font.pixelSize: fontSize; font.family: Theme.font
                MouseArea { id: ma; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: backend.setLang(modelData) }
            }
        }
    }
}
