import QtQuick
import ".."

Uebung {
    id: feld
    property int nr: 0
    property int antwort: -1        // -1 noch keine, 0 falsch, 1 richtig
    readonly property var faelle: mit.faelle || []
    readonly property var fall: faelle[Math.min(nr, faelle.length - 1)] || ({ von: "", text: "", weil: "", echt: true })
    readonly property bool letzter: nr === faelle.length - 1
    fertig: letzter && antwort >= 0
    function sage(echt) { antwort = echt === fall.echt ? 1 : 0; }
    Rollfeld {
        id: rolle
        anchors.fill: parent
        Column {
            width: rolle.width - 12
            spacing: 14
            Flaeche {
                width: parent.width
                height: brief.height + 36
                Column {
                    id: brief
                    x: 22; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 44
                    spacing: 6
                    Satz { width: parent.width; px: 15; color: Thema.neben; text: "Nachricht " + (feld.nr + 1) + " von " + feld.faelle.length }
                    Satz { width: parent.width; px: 19; font.weight: Font.Bold; text: feld.fall.von }
                    Satz { width: parent.width; px: 20; text: feld.fall.text }
                }
            }
            Row {
                visible: feld.antwort < 0
                spacing: 14
                Taster { bild: "haken"; text: "Das ist echt"; onClicked: feld.sage(true) }
                Taster { bild: "schild"; text: "Das ist Betrug"; onClicked: feld.sage(false) }
            }
            Flaeche {
                visible: feld.antwort >= 0
                width: parent.width
                height: urteil.height + 32
                color: Qt.alpha(feld.antwort === 1 ? "#4aa96c" : "#f2a134", .22)
                Column {
                    id: urteil
                    x: 22; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 44
                    spacing: 4
                    Satz { px: 20; font.weight: Font.Bold; text: feld.antwort === 1 ? "Richtig!" : "Schau noch einmal genau hin." }
                    Satz { width: parent.width; px: 17; text: feld.fall.weil }
                }
            }
            Taster { visible: feld.antwort >= 0 && !feld.letzter; betont: true; text: "Nächste Nachricht"; onClicked: { feld.antwort = -1; feld.nr++; } }
        }
    }
}
