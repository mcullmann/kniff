import QtQuick
import ".."

// Großes Feld zum Anklicken, auch mit der Tastatur: links ein Bild, rechts Name und ein Satz dazu, oben rechts ein Zeichen, wenn es erledigt ist.
Rectangle {
    id: feld
    property string bild: ""
    property string name: ""
    property string text: ""
    property string fertig: ""      // Name des Zeichens
    property bool dran: false
    property int px: 18
    signal nimm()
    radius: Math.max(10, Thema.ecke)
    color: Qt.alpha(fertig || dran ? Thema.akzent : Thema.text, (fertig || dran ? .16 : .055) + (maus.containsMouse ? .08 : 0))
    border.width: dran || activeFocus ? 2 : 1
    border.color: dran || activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .09)
    implicitHeight: worte.height + px * 1.6
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: name + ". " + text
    Accessible.onPressAction: nimm()
    Keys.onReturnPressed: nimm()
    Keys.onEnterPressed: nimm()
    Keys.onSpacePressed: nimm()
    Bild { id: zeichen; x: 16; anchors.verticalCenter: parent.verticalCenter; width: Math.round(feld.px * 2.1); height: width; zeichen: feld.bild; farbe: Thema.akzent }
    Column {
        id: worte
        x: zeichen.width + 32; anchors.verticalCenter: parent.verticalCenter
        width: parent.width - x - 12
        spacing: 2
        Satz { width: parent.width - (feld.fertig ? 24 : 0); px: feld.px; font.weight: Font.Bold; text: feld.name }
        Satz { width: parent.width; px: Math.round(feld.px * .8); color: Thema.neben; text: feld.text }
    }
    Bild { visible: feld.fertig !== ""; anchors { right: parent.right; top: parent.top; margins: 10 } width: 22; height: 22; zeichen: feld.fertig; farbe: feld.fertig === "sternvoll" ? "#f2b134" : Thema.akzent }
    MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; onClicked: feld.nimm() }
}
