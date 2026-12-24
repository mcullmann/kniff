import QtQuick
import QtQuick.Controls.Basic

// Runder Knopf nur mit Zeichen; der Name erscheint als Hinweis.
Button {
    id: knopf
    property string bild: ""
    property int groesse: 20
    property color farbe: Thema.text
    Accessible.name: text
    padding: 8
    contentItem: Item {
        implicitWidth: knopf.groesse
        implicitHeight: knopf.groesse
        Bild { anchors.centerIn: parent; width: knopf.groesse; height: knopf.groesse; zeichen: knopf.bild; farbe: knopf.farbe }
    }
    background: Rectangle {
        radius: Thema.ecke
        color: Qt.alpha(knopf.farbe, knopf.down ? .24 : knopf.hovered ? .14 : 0)
        border.width: knopf.activeFocus ? 2 : 0
        border.color: Thema.akzent
    }
    ToolTip { visible: knopf.hovered; text: knopf.text; delay: 500 }
    Keys.onReturnPressed: clicked()
}
