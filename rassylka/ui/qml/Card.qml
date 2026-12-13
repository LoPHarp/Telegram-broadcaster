import QtQuick

// A rounded card on the page background (the Pult, Planner and Messenger layouts).
Rectangle {
    property bool flat: false      // no border (a card inside a card)
    color: flat ? Theme.panelHeader : Theme.panel
    radius: 10
    border.color: Theme.islandBorder
    border.width: flat ? 0 : 1
}
