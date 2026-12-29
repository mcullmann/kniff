import QtQuick
import QtQuick.Layouts
import ".."

// Wenn etwas passiert, tut Rastona etwas.
Column {
    id: seite
    spacing: 20
    Karte {
        width: parent.width
        titel: "Neue Automatik"
        Stellzeile {
            width: parent.width
            z_: ({ name: "Wann soll etwas passieren?", art: "wahl", werte: [["", "Auswählen …"]].concat(Werk.ereignisse), bild: "plus" })
            wert: ""
            onGeaendert: neu => { if (neu) Werk.neueAutomatik(neu); gezeigt = ""; }
        }
    }
    Schrift { width: parent.width; visible: Werk.automatik.length === 0; color: Thema.neben; wrapMode: Text.WordWrap; text: "Noch nichts eingerichtet. Zwei Beispiele: Bei Sonnenuntergang wechselt der Skin mit dem Befehl „rastona setze graphit“. Beim Anmelden startet dein Skript." }
    Repeater {
        model: Werk.automatik.length
        Karte {
            id: karte
            required property int index
            readonly property var a: Werk.automatik[index] || ({ wann: "", um: "", was: "", nach: 0, an: false })
            width: seite.width
            Item {
                width: parent.width; height: 52
                RowLayout {
                    anchors { fill: parent; leftMargin: 16; rightMargin: 10 }
                    spacing: 10
                    Schrift { Layout.fillWidth: true; font.weight: Font.DemiBold; elide: Text.ElideRight; text: karte.a.wann === "uhrzeit" ? "Jeden Tag um " + karte.a.um + " Uhr" : (Werk.ereignisse.find(e => e[0] === karte.a.wann) || ["", ""])[1] }
                    Knopf { text: "Ausprobieren"; enabled: karte.a.was !== ""; onClicked: Werk.probiere(karte.index) }
                    Umschalter { Accessible.name: "Eingeschaltet"; checked: karte.a.an; onToggled: Werk.setzeAutomatik(karte.index, "an", checked) }
                    Bildknopf { bild: "muell"; groesse: 16; text: "Löschen"; onClicked: Werk.wegAutomatik(karte.index) }
                }
            }
            Stellzeile { width: parent.width; strich: true; z_: ({ name: "Das passiert", art: "aktion" }); wert: karte.a.was; onGeaendert: neu => Werk.setzeAutomatik(karte.index, "was", neu) }
            Stellzeile { width: parent.width; strich: true; visible: karte.a.wann === "uhrzeit"; z_: ({ name: "Uhrzeit", hilfe: "Zum Beispiel: 19:30", art: "text" }); wert: karte.a.um; onGeaendert: neu => { Werk.setzeAutomatik(karte.index, "um", neu.trim().padStart(5, "0")); gezeigt = karte.a.um; } }
            Stellzeile { width: parent.width; strich: true; visible: !["uhrzeit", "sonnenaufgang", "sonnenuntergang"].includes(karte.a.wann); z_: ({ name: "Vorher warten", art: "zahl", von: 0, bis: 600, schritt: 5, einheit: "s" }); wert: karte.a.nach; onGeaendert: neu => Werk.setzeAutomatik(karte.index, "nach", neu) }
        }
    }
}
