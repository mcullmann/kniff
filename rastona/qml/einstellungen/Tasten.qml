import QtQuick
import QtQuick.Layouts
import ".."
import "../Tipps.js" as Tipps

// Tastenkürzel lernen, nachlesen und selbst belegen.
Column {
    id: seite
    spacing: 20
    property bool aendern: R.werte["rastona.erweitert"]
    property string gesucht: ""
    Karte {
        width: parent.width
        titel: "Lernen"
        Stellzeile { width: parent.width; z_: ({ name: "Lerntipps in der Leiste zeigen", art: "schalter", bild: "tipp" }); wert: K.tippsAn; onGeaendert: neu => K.tippsAn = neu }
        Stellzeile { width: parent.width; strich: true; z_: ({ name: "Trick-Sammlung", hilfe: Tipps.lernbar(Werk.tasten).filter(t => K.gelernt.includes(t.id)).length + " von " + Tipps.lernbar(Werk.tasten).length + " gelernt", art: "knopf", bild: "stern" }); wert: "Öffnen"; onGeaendert: K.tue("tricks") }
        Stellzeile { width: parent.width; strich: true; z_: ({ name: "Tastaturkarte", art: "knopf", bild: "tastatur" }); wert: "Öffnen"; onGeaendert: K.tue("karte") }
        Stellzeile { width: parent.width; strich: true; z_: ({ name: "Erste Schritte", hilfe: "Der Computer von Anfang an erklärt und Anleitungen zu allem, was Rastona kann", art: "knopf", bild: "stern" }); wert: "Starten"; onGeaendert: K.tue("erste-schritte") }
        Stellzeile { width: parent.width; strich: true; z_: ({ name: "„Erste Schritte“ nach dem Anmelden zeigen", art: "schalter", bild: "monitor" }); wert: Anfang.beimStart; onGeaendert: neu => Anfang.beimStart = neu }
        Stellzeile { width: parent.width; strich: true; z_: ({ name: "Rundgang", hilfe: "Skin, WLAN, die ersten Tasten und deine Dateien, wie beim ersten Start", art: "knopf", bild: "fahne" }); wert: "Starten"; onGeaendert: K.tue("rundgang") }
    }
    Karte {
        width: parent.width
        visible: !seite.aendern
        titel: "Alle Tasten"
        Repeater {
            model: seite.aendern ? [] : Tipps.belegt(Werk.tasten).filter(t => t.tasten.length > 0)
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
    Knopf { visible: !seite.aendern; bild: "stift"; text: "Tasten selbst belegen"; onClicked: seite.aendern = true }

    // ---- Selbst belegen
    Karte {
        width: parent.width
        visible: seite.aendern
        titel: "Etwas Neues auf eine Taste legen"
        Item {
            width: parent.width
            height: neu.implicitHeight + 28
            RowLayout {
                id: neu
                x: 16; y: 14
                width: parent.width - 32
                spacing: 10
                Aktionswahl { id: neueAktion; Layout.fillWidth: true; Layout.alignment: Qt.AlignTop; name: "Aktion"; onGewaehlt: a => wert = a }
                Knopf { Layout.alignment: Qt.AlignTop; text: "Taste drücken …"; bild: "tastatur"; betont: true; enabled: neueAktion.wert !== ""; onClicked: Werk.fange(neueAktion.wert, "") }
            }
        }
    }
    RowLayout {
        width: parent.width
        visible: seite.aendern
        spacing: 10
        Eingabe { Layout.fillWidth: true; placeholderText: "Aktion oder Taste suchen"; Accessible.name: placeholderText; onTextChanged: seite.gesucht = text.trim().toLowerCase() }
        Knopf { visible: Werk.eigeneTasten > 0; bild: "widerruf"; text: sicher ? "Wirklich alle?" : "Alle zurücksetzen"; property bool sicher: false; onClicked: { if (sicher) Werk.tastenZurueck(""); sicher = !sicher; } }
    }
    Repeater {
        model: seite.aendern ? Werk.tastenliste.map(g => ({ gruppe: g.gruppe, zeilen: g.zeilen.filter(z => !seite.gesucht || (g.gruppe + " " + z.name + " " + z.tasten.map(t => t.zeigt.join("+")).join(" ")).toLowerCase().includes(seite.gesucht)) })).filter(g => g.zeilen.length) : []
        Karte {
            id: gruppe
            required property var modelData
            width: seite.width
            titel: modelData.gruppe
            Repeater {
                model: gruppe.modelData.zeilen
                Item {
                    id: reihe
                    required property var modelData
                    required property int index
                    width: parent.width
                    height: Math.max(46, kombis.implicitHeight + 16)
                    Rectangle { visible: reihe.index > 0; x: 14; width: parent.width - 28; height: 1; color: Qt.alpha(Thema.text, .08) }
                    RowLayout {
                        anchors { fill: parent; leftMargin: 16; rightMargin: 10 }
                        spacing: 8
                        Schrift { Layout.fillWidth: true; text: reihe.modelData.name; textFormat: Text.PlainText; elide: Text.ElideRight }
                        Column {
                            id: kombis
                            spacing: 6
                            Repeater {
                                model: reihe.modelData.tasten
                                Row {
                                    id: kombi
                                    required property var modelData
                                    anchors.right: parent.right
                                    spacing: 4
                                    Rectangle {
                                        width: tasten.width + 12; height: 32; radius: Thema.kaertchen
                                        color: Qt.alpha(Thema.text, druck.containsMouse ? .12 : 0)
                                        Row { id: tasten; anchors.centerIn: parent; spacing: 4; Repeater { model: kombi.modelData.zeigt; Taste { required property string modelData; text: modelData; schrift: Thema.text; groesse: 12 } } }
                                        MouseArea { id: druck; anchors.fill: parent; hoverEnabled: true; onClicked: Werk.fange(reihe.modelData.aktion, kombi.modelData.kombi); Accessible.role: Accessible.Button; Accessible.name: "Ändern: " + kombi.modelData.zeigt.join(" ") }
                                    }
                                    Bildknopf { bild: "zu"; groesse: 11; padding: 6; anchors.verticalCenter: parent.verticalCenter; text: "Taste frei machen"; onClicked: Werk.loese(kombi.modelData.kombi) }
                                }
                            }
                        }
                        Bildknopf { visible: reihe.modelData.anders; bild: "widerruf"; groesse: 15; padding: 8; text: "Zurück zur Vorgabe"; onClicked: Werk.tastenZurueck(reihe.modelData.aktion) }
                        Bildknopf { bild: "plus"; groesse: 15; padding: 8; text: "Taste dazu"; onClicked: Werk.fange(reihe.modelData.aktion, "") }
                    }
                }
            }
        }
    }
    Tastenfang {}
}
