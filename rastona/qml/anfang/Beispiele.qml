import QtQuick
import ".."

// Was man tun will, und wie das Programm dafür heißt.
Blatt {
    id: feld
    property var zeilen: []
    Grid {
        id: gitter
        width: feld.width - 12
        columns: width > 640 ? 2 : 1
        spacing: 12
        Repeater {
            model: feld.zeilen
            Flaeche {
                id: karte
                required property var modelData
                width: (gitter.width - (gitter.columns - 1) * 12) / gitter.columns
                height: worte.height + 32
                Bild { x: 20; anchors.verticalCenter: parent.verticalCenter; width: 36; height: 36; zeichen: karte.modelData.bild; farbe: Thema.akzent }
                Column {
                    id: worte
                    x: 76; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - x - 14
                    spacing: 3
                    Satz { width: parent.width; text: karte.modelData.text; px: 17 }
                    Satz { width: parent.width; text: karte.modelData.name; px: 19; font.weight: Font.Bold }
                }
            }
        }
    }
}
