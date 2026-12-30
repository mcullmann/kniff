import QtQuick
import ".."

Uebung {
    id: feld
    property string name: ""
    property bool leer: false
    fertig: name !== ""
    hinweis: fertig ? "So liegt ein Brief dann im Ordner „Dokumente“. Dieser hier war nur zum Üben." : leer ? "Der Name fehlt noch. Schreib zum Beispiel: Brief an Oma" : ""
    Row {
        anchors.fill: parent
        spacing: 18
        Rectangle {
            width: parent.width * .4; height: parent.height
            radius: 6
            color: "#fbfaf6"
            Satz { x: 24; y: 22; width: parent.width - 48; color: "#2b2b2b"; px: 18; lineHeight: 1.3; text: "Liebe Oma,\n\nich lerne gerade, wie man am Computer schreibt.\n\nBis bald!" }
        }
        Flaeche {
            width: parent.width * .6 - 18; height: parent.height
            Column {
                visible: !feld.fertig
                x: 24; y: 22
                width: parent.width - 48
                spacing: 12
                Satz { text: "Name:"; px: 18 }
                Eingabe {
                    id: eingabe
                    width: parent.width
                    font.pixelSize: Math.round(21 * (Anfang.gross ? 1.25 : 1))
                    maximumLength: 40
                    Accessible.name: "Name"
                    onAccepted: knopf.clicked()
                    Component.onCompleted: forceActiveFocus()
                }
                Row { spacing: 10; Bild { width: 24; height: 24; zeichen: "ordner"; farbe: Thema.akzent } Satz { text: "Ordner: Dokumente"; px: 17; color: Thema.neben } }
                Taster { id: knopf; betont: true; text: "Speichern"; onClicked: { if (eingabe.text.trim()) feld.name = eingabe.text.trim(); else { feld.leer = true; eingabe.forceActiveFocus(); } } }
            }
            Column {
                visible: feld.fertig
                anchors.centerIn: parent
                width: parent.width - 48
                spacing: 10
                Bild { anchors.horizontalCenter: parent.horizontalCenter; width: 72; height: 72; zeichen: "blatt"; farbe: Thema.akzent }
                Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: feld.name; px: 20; font.weight: Font.Bold }
                Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "Gespeichert"; px: 17; color: Thema.neben }
            }
        }
    }
}
