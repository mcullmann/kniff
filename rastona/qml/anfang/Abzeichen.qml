import QtQuick
import ".."

// Ein Abzeichen: verdient farbig, sonst grau und mit dem Weg dorthin.
Flaeche {
    id: feld
    property var a: ({ name: "", text: "", bild: "stern" })
    property bool da: false
    Accessible.role: Accessible.StaticText
    Accessible.name: a.name + (da ? ", verdient. " : ", noch offen. ") + a.text
    Rectangle {
        id: marke
        x: 14; anchors.verticalCenter: parent.verticalCenter
        width: 66; height: 66; radius: 33
        color: feld.da ? "#f2b134" : Qt.alpha(Thema.text, .08)
        Rectangle { anchors.centerIn: parent; width: 54; height: 54; radius: 27; color: feld.da ? "#ffd97a" : "transparent"; border.width: 2; border.color: feld.da ? "#c98a10" : Qt.alpha(Thema.text, .15) }
        Bild { anchors.centerIn: parent; width: 32; height: 32; zeichen: feld.a.bild; farbe: feld.da ? "#3a2600" : Thema.neben }
    }
    Column {
        x: 94; anchors.verticalCenter: parent.verticalCenter
        width: parent.width - x - 14
        spacing: 2
        Satz { width: parent.width; px: 18; font.weight: Font.Bold; color: feld.da ? Thema.text : Thema.neben; text: feld.a.name }
        Satz { width: parent.width; px: 14; color: Thema.neben; text: feld.a.text }
    }
}
