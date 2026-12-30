import QtQuick
import QtQuick.Layouts
import ".."
import "../einstellungen"
import "../Tipps.js" as Tipps

// Zum Schluss drei Wege, mit denen man alles andere findet, und zwei Schalter.
Rollfeld {
    id: feld
    Column {
        width: feld.width - 10
        spacing: 20
        Karte {
            width: parent.width
            rand: 6
            Repeater {
                model: ["suche", "karte", "einstellungen"].map(id => Tipps.belegt(Werk.tasten).find(t => t.id === id)).filter(t => t.tasten.length > 0)
                Item {
                    id: zeile
                    required property var modelData
                    width: parent.width
                    height: 50
                    RowLayout {
                        anchors { fill: parent; leftMargin: 14; rightMargin: 14 }
                        spacing: 16
                        Row {
                            Layout.preferredWidth: 90
                            spacing: 6
                            Repeater { model: zeile.modelData.tasten; Taste { required property string modelData; text: modelData; schrift: Thema.text; groesse: 15 } }
                        }
                        Schrift { Layout.fillWidth: true; text: zeile.modelData.text; font.pixelSize: 16; wrapMode: Text.WordWrap }
                    }
                }
            }
        }
        Karte {
            width: parent.width
            Stellzeile { width: parent.width; z_: ({ name: "Kleine Tipps in der Leiste", hilfe: "Ab und zu ein Trick. Was du kannst, klickst du weg.", art: "schalter", bild: "tipp" }); wert: K.tippsAn; onGeaendert: neu => K.tippsAn = neu }
            Stellzeile { width: parent.width; strich: true; z_: ({ name: "Für Experten: alles zeigen", hilfe: "Zeigt überall viele weitere Einstellungen. Das geht auch später.", art: "schalter", bild: "zahnrad" }); wert: R.werte["rastona.erweitert"]; onGeaendert: neu => K.erweitert = neu }
        }
    }
}
