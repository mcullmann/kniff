import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Müllabfuhr"
    readonly property var arten: [["Restmüll", "#4b5563"], ["Papier", "#2f6fd0"], ["Bio", "#7a5230"], ["Gelbe Tonne", "#e0b400"], ["Glas", "#2ba56b"]]
    readonly property string heute: karte.zeit.heute
    // Je Tonne der nächste Tag, an dem sie geleert wird
    readonly property var naechste: karte.o.liste.map(t => {
        const erster = Worte.ausSchluessel(t.tag), jetzt = Worte.ausSchluessel(heute), n = Worte.tageBis(erster, jetzt), takt = 7 * t.wochen;
        erster.setDate(erster.getDate() + (n > 0 ? Math.ceil(n / takt) * takt : 0));
        return { text: t.text, farbe: t.farbe, tag: Worte.schluessel(erster), in_: Worte.tageBis(jetzt, erster) };
    }).sort((a, b) => a.in_ - b.in_)
    // Fällt vorher in derselben Woche ein Feiertag, kommt die Müllabfuhr oft später.
    function verschoben(tag) {
        const d = Worte.ausSchluessel(tag);
        for (let i = (d.getDay() + 6) % 7; i >= 0; i--) {
            const t = Worte.ausSchluessel(tag); t.setDate(t.getDate() - i);
            if ((karte.zeit.nachTag[Worte.schluessel(t)] || []).some(x => x.kalender === "Feiertage")) return true;
        }
        return false;
    }
    property int aendert: -1            // Nummer der Tonne, die gerade geändert wird
    spacing: 6
    Schrift { visible: feld.naechste.length === 0 && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Trage ein, wann welche Tonne geleert wird. Am Abend vorher sagt Rastona Bescheid." }
    Knopf { visible: feld.naechste.length === 0 && !feld.karte.einstellen; bild: "plus"; betont: true; text: "Tonne eintragen"; onClicked: feld.karte.einstellen = true }
    Repeater {
        model: feld.karte.einstellen ? [] : feld.naechste
        RowLayout {
            id: z
            required property var modelData
            spacing: 10
            Rectangle { implicitWidth: 26; implicitHeight: 30; radius: 4; color: z.modelData.farbe || Thema.akzent; border.width: 1; border.color: Qt.alpha(Thema.text, .25); Bild { anchors.centerIn: parent; width: 18; height: 18; zeichen: "muell"; farbe: "#ffffff" } }
            ColumnLayout {
                spacing: 0
                Schrift { Layout.fillWidth: true; text: z.modelData.text; font.weight: z.modelData.in_ < 2 ? Font.DemiBold : Font.Normal; elide: Text.ElideRight }
                Schrift { visible: feld.verschoben(z.modelData.tag); Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Feiertag in dieser Woche, vielleicht später" }
            }
            Schrift { text: z.modelData.in_ === 0 ? "heute" : z.modelData.in_ === 1 ? "morgen" : z.modelData.in_ < 7 ? "in " + z.modelData.in_ + " Tagen" : Worte.tagname(z.modelData.tag, feld.karte.zeit.jetzt).replace(/^(..)[a-z]*/, "$1"); font.weight: z.modelData.in_ < 2 ? Font.DemiBold : Font.Normal; color: z.modelData.in_ < 2 ? Thema.text : Thema.neben }
        }
    }
    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 6
        Repeater {
            model: feld.karte.o.liste
            RowLayout {
                required property var modelData
                required property int index
                Rectangle { implicitWidth: 14; implicitHeight: 14; radius: 4; color: modelData.farbe || Thema.akzent }
                Schrift { Layout.fillWidth: true; elide: Text.ElideRight; text: modelData.text + ", " + (modelData.wochen === 1 ? "jede Woche" : "alle " + modelData.wochen + " Wochen") }
                Bildknopf { bild: "stift"; groesse: 13; padding: 6; text: modelData.text + " ändern"; onClicked: { feld.aendert = index; was.text = modelData.text; wann.text = Worte.kurzdatum(Worte.ausSchluessel(feld.naechste.find(t => t.text === modelData.text && t.farbe === modelData.farbe).tag), true); takt.currentIndex = modelData.wochen - 1; } }
                Sicher { text: "Entfernen"; onJa: feld.karte.setze("liste", feld.karte.o.liste.filter((a, i) => i !== index)) }
            }
        }
        Schrift { text: feld.aendert < 0 ? "Neue Tonne" : "Tonne ändern"; color: Thema.neben }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Repeater { model: feld.arten; Knopf { required property var modelData; text: modelData[0]; padding: 6; betont: was.text === modelData[0]; onClicked: was.text = modelData[0] } }
        }
        Eingabe { id: was; Layout.fillWidth: true; placeholderText: "Name" }
        Eingabe { id: wann; readonly property string tag: Worte.lies(text, feld.karte.zeit.jetzt); Layout.fillWidth: true; placeholderText: "Nächste Abholung, zum Beispiel 14.1." }
        Auswahl { id: takt; Layout.fillWidth: true; Accessible.name: "Wie oft"; model: ["Jede Woche", "Alle 2 Wochen", "Alle 3 Wochen", "Alle 4 Wochen"]; currentIndex: 1 }
        Knopf {
            text: feld.aendert < 0 ? "Eintragen" : "Ändern"; betont: true; enabled: was.text.trim() !== "" && wann.tag !== ""
            onClicked: {
                const a = feld.arten.find(a => a[0] === was.text);
                const neu = { text: was.text.trim(), tag: wann.tag, wochen: takt.currentIndex + 1, farbe: a ? a[1] : "" }, l = feld.karte.o.liste;
                feld.karte.setze("liste", feld.aendert in l ? l.map((t, i) => i === feld.aendert ? neu : t) : l.concat([neu]));
                was.text = wann.text = "";
                feld.aendert = -1;
            }
        }
    }
}
