import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: karte.daten.name || "Schlagzeilen"
    property int mehr: 0
    readonly property int anzahl: (karte.viel ? 40 : karte.o.anzahl) + mehr
    function worte(s) { return s.toLowerCase().split(",").map(w => w.trim()).filter(w => w); }
    readonly property var liste: {
        const nur = worte(karte.o.nur), ohne = worte(karte.o.ohne);
        return (karte.daten.liste || []).filter(x => { const t = x.titel.toLowerCase(); return (!nur.length || nur.some(w => t.includes(w))) && !ohne.some(w => t.includes(w)); });
    }
    spacing: 2
    WidgetTipp {
        kennung: "widget-schlagzeilen"
        passt: !feld.karte.einstellen && feld.karte.o.adresse.includes("tagesschau.de") && feld.karte.o.weitere === ""
        text: "Hier passen auch Sport, dein Hobby oder die Zeitung aus deiner Stadt."
        knopf: "Andere Seite wählen"
        onGedrueckt: feld.karte.einstellen = true
    }
    Schrift { visible: !feld.karte.einstellen && !feld.liste.length && !feld.karte.daten.fehler; text: feld.karte.daten.stand && !feld.karte.daten.laedt ? "Nichts Passendes dabei." : "Schaue nach …"; color: Thema.neben }
    Repeater {
        model: feld.karte.einstellen ? [] : feld.liste.slice(0, feld.anzahl)
        Zeile {
            id: zeile
            required property var modelData
            Layout.fillWidth: true
            Layout.leftMargin: -6
            Layout.rightMargin: -6
            padding: 6
            leftPadding: 6
            text: modelData.titel
            onClicked: Widgets.oeffne("", modelData.link)
            contentItem: ColumnLayout {
                spacing: 0
                Schrift { Layout.fillWidth: true; text: zeile.modelData.titel; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; font.pixelSize: 13 }
                Schrift { visible: text !== ""; text: [Worte.vor(zeile.modelData.zeit, feld.karte.zeit.jetzt), feld.karte.daten.name ? "" : zeile.modelData.quelle || ""].filter(x => x).join("  ·  "); font.pixelSize: 13; color: Thema.neben }
            }
        }
    }
    Knopf { visible: !feld.karte.einstellen && feld.liste.length > feld.anzahl; text: "Mehr zeigen"; padding: 6; onClicked: feld.mehr += 10 }
    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 6
        Repeater {
            model: [["Tagesschau", "Nachrichten aus aller Welt", "https://www.tagesschau.de/index~rss2.xml"], ["Sportschau", "Alles über Sport", "https://www.sportschau.de/index~atom.xml"]]
            Wahlzeile { required property var modelData; text: modelData[0]; dazu: modelData[1]; bild: "zeitung"; gewaehlt: feld.karte.o.adresse === modelData[2]; onClicked: { feld.karte.setze("adresse", modelData[2]); feld.karte.einstellen = false; } }
        }
        Schrift { text: "Eine andere Seite"; color: Thema.neben; Layout.topMargin: 4 }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; font.pixelSize: 13; text: "Viele Seiten bieten ihre Schlagzeilen als RSS an. Füge hier die RSS-Adresse ein." }
        Eingabe { id: adresse; Layout.fillWidth: true; placeholderText: "RSS-Adresse"; Component.onCompleted: text = feld.karte.o.adresse; onAccepted: weiter.clicked() }
        Knopf { id: weiter; text: "Übernehmen"; betont: true; onClicked: { feld.karte.setze("adresse", adresse.text.trim()); feld.karte.einstellen = false; } }
    }
}
