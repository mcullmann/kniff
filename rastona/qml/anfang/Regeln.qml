import QtQuick
import ".."

// Ein paar Sätze mit Bild, jeder für sich.
Blatt {
    id: feld
    property var zeilen: []
    Column {
        width: feld.width - 12
        spacing: 12
        Repeater {
            model: feld.zeilen
            Flaeche {
                id: karte
                required property var modelData
                width: parent.width
                height: worte.height + 30
                Rectangle {
                    x: 18; anchors.verticalCenter: parent.verticalCenter
                    width: 56; height: 56; radius: 28
                    color: Qt.alpha(Thema.akzent, .2)
                    Bild { anchors.centerIn: parent; width: 30; height: 30; zeichen: karte.modelData.bild }
                }
                Column {
                    id: worte
                    x: 94; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - x - 20
                    spacing: 4
                    Satz { width: parent.width; text: karte.modelData.titel; px: 20; font.weight: Font.Bold }
                    Satz { width: parent.width; text: Anfang.satz(karte.modelData.text); px: 17 }
                }
            }
        }
    }
}
