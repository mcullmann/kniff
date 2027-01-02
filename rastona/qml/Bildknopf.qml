import QtQuick
import QtQuick.Controls.Basic

// Runder Knopf nur mit Zeichen; der Name erscheint als Hinweis.
Button {
    id: knopf
    property string bild: ""
    property string symbol: ""      // eigenes Bild statt des Zeichens
    property int groesse: 20
    property string wort: ""        // kurzes Wort unter dem Zeichen
    property bool eckig: false      // für Knöpfe, die am Rand anliegen
    property color farbe: Thema.text
    Accessible.name: text
    padding: 8
    contentItem: Item {
        implicitWidth: knopf.groesse
        implicitHeight: knopf.groesse
        Bild { anchors.centerIn: parent; anchors.verticalCenterOffset: knopf.wort ? -9 : 0; width: knopf.groesse; height: knopf.groesse; symbol: knopf.symbol; zeichen: symbol === "" ? knopf.bild : ""; farbe: knopf.farbe }
        Schrift { visible: knopf.wort !== ""; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: -1 } text: knopf.wort; font.pixelSize: 12; color: knopf.farbe }
    }
    background: Rectangle {
        radius: knopf.eckig ? 0 : Thema.ecke
        color: Qt.alpha(knopf.farbe, knopf.down ? .24 : knopf.hovered ? .14 : 0)
        Behavior on color { ColorAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
        border.width: knopf.activeFocus ? 2 : 0
        border.color: Thema.akzent
    }
    Kurzhinweis { visible: knopf.hovered; text: knopf.text }
    Keys.onReturnPressed: clicked()
}
