import QtQuick
import QtQuick.Layouts
import ".."
import "../Tipps.js" as Tipps

// Alle Tastenkürzel zum Nachlesen und Ausprobieren.
Column {
    id: seite
    spacing: 20
    Karte {
        width: parent.width
        titel: "Lernen"
        Stellzeile { width: parent.width; z_: ({ name: "Lerntipps in der Leiste zeigen", art: "schalter", bild: "tipp" }); wert: K.tippsAn; onGeaendert: neu => K.tippsAn = neu }
        Stellzeile { width: parent.width; strich: true; z_: ({ name: "Trick-Sammlung", hilfe: K.gelernt.length + " von " + Tipps.lernbar().length + " gelernt", art: "knopf", bild: "stern" }); wert: "Öffnen"; onGeaendert: K.tue("tricks") }
        Stellzeile { width: parent.width; strich: true; z_: ({ name: "Tastaturkarte", art: "knopf", bild: "tastatur" }); wert: "Öffnen"; onGeaendert: K.tue("karte") }
    }
    Karte {
        width: parent.width
        titel: "Alle Tasten"
        Repeater {
            model: Tipps.alle.filter(t => t.tasten.length > 0)
            Item {
                id: zeile
                required property var modelData
                width: parent.width
                height: 44
                RowLayout {
                    anchors { fill: parent; leftMargin: 16; rightMargin: 16 }
                    Schrift { Layout.fillWidth: true; text: zeile.modelData.name; elide: Text.ElideRight }
                    Repeater { model: zeile.modelData.tasten; Taste { required property string modelData; text: modelData; schrift: Thema.text; groesse: 12 } }
                }
            }
        }
    }
}
