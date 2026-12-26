import QtQuick
import ".."

// Je eine Karte für alles, was die eigenen Dateien schützt. Die Texte stehen in daten/rundgang.json.
Rollfeld {
    id: feld
    property var karten: []
    Column {
        width: feld.width - 10
        spacing: 14
        Repeater {
            model: feld.karten
            Rectangle {
                id: karte
                required property var modelData
                width: parent.width
                height: Math.max(118, worte.height + 36)
                radius: Math.max(10, Thema.ecke)
                color: Qt.alpha(Thema.text, .055)
                border.width: 1
                border.color: Qt.alpha(Thema.text, .07)
                Rectangle {
                    x: 20; anchors.verticalCenter: parent.verticalCenter
                    width: 56; height: 56; radius: 28
                    color: Qt.alpha(Thema.akzent, .22)
                    Bild { anchors.centerIn: parent; width: 28; height: 28; zeichen: karte.modelData.zeichen }
                }
                Column {
                    id: worte
                    x: 96; anchors.verticalCenter: parent.verticalCenter
                    width: knopf.x - x - 18
                    spacing: 5
                    Schrift { width: parent.width; text: karte.modelData.titel; font.pixelSize: 18; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                    Schrift { width: parent.width; text: karte.modelData.text; font.pixelSize: 15; color: Thema.neben; wrapMode: Text.WordWrap }
                }
                Knopf { id: knopf; x: parent.width - width - 18; anchors.verticalCenter: parent.verticalCenter; text: karte.modelData.knopf; onClicked: Gang.oeffne(karte.modelData.id) }
            }
        }
    }
}
