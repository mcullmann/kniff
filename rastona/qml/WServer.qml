import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property var liste: karte.o.liste
    readonly property int aus: liste.filter(z => Widgets.server[z.ziel] && Widgets.server[z.ziel].gilt === false).length
    readonly property bool alleDa: liste.every(z => Widgets.server[z.ziel] && Widgets.server[z.ziel].gilt === true)
    readonly property string titel: karte.einstellen || liste.length === 0 ? "Läuft alles?" : aus ? (aus === 1 ? "Eins antwortet nicht" : aus + " antworten nicht") : alleDa ? "Alles läuft" : "Sehe nach …"
    function dazu() {
        const z = ziel.text.trim();
        if (!z || liste.some(a => a.ziel === z)) return;
        karte.setze("liste", liste.concat([{ ziel: z, text: name.text.trim() || z.replace(/^https?:\/\//, "").replace(/\/$/, "") }]));
        ziel.text = name.text = "";
        ziel.forceActiveFocus();
    }
    spacing: 6
    Schrift { visible: feld.liste.length === 0 && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Behalte Webseiten, Server oder den Drucker im Blick. Fällt etwas aus, sagt Rastona Bescheid." }
    Knopf { visible: feld.liste.length === 0 && !feld.karte.einstellen; betont: true; bild: "plus"; text: "Etwas hinzufügen"; onClicked: feld.karte.einstellen = true }
    Sortierliste {
        werte: feld.liste
        hoch: feld.karte.einstellen ? 34 : 26
        ordnen: feld.karte.einstellen
        onGeordnet: neu => feld.karte.setze("liste", neu)
        zeile: RowLayout {
            id: z
            readonly property var ding: parent ? parent.daten : null
            readonly property int nr: parent ? parent.nr : -1
            readonly property string ziel: ding ? ding.ziel : ""
            readonly property var s: Widgets.server[ziel] || null
            spacing: 9
            Rectangle { implicitWidth: 12; implicitHeight: 12; radius: 6; color: !z.s || z.s.gilt === null ? Qt.alpha(Thema.text, .3) : z.s.gilt ? "#2ba56b" : "#e0533d" }
            Schrift {
                Layout.fillWidth: true
                text: z.ding ? z.ding.text : ""
                elide: Text.ElideRight
                HoverHandler { enabled: z.ziel.startsWith("http"); cursorShape: Qt.PointingHandCursor }
                TapHandler { enabled: z.ziel.startsWith("http"); onTapped: Widgets.oeffne("", z.ziel) }
            }
            Schrift { visible: !feld.karte.einstellen; font.pixelSize: 12; color: Thema.neben; text: !z.s ? "sehe nach …" : z.s.text || (z.s.an ? z.s.ms + " ms" : "") }
            Sicher { visible: feld.karte.einstellen; text: "Entfernen"; onJa: feld.karte.setze("liste", feld.liste.filter((a, i) => i !== z.nr)) }
        }
    }
    // Ordnen soll niemand erst suchen müssen.
    Knopf { visible: feld.liste.length > 1 && !feld.karte.einstellen; padding: 5; bild: "liste"; text: "Ordnen"; onClicked: feld.karte.einstellen = true }
    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 6
        Eingabe { id: ziel; Layout.fillWidth: true; placeholderText: "Adresse: www.beispiel.de oder 192.168.1.10"; onAccepted: feld.dazu() }
        Eingabe { id: name; Layout.fillWidth: true; placeholderText: "Wie soll es heißen?"; onAccepted: feld.dazu() }
        Knopf { text: "Hinzufügen"; betont: true; enabled: ziel.text.trim() !== ""; onClicked: feld.dazu() }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Mit https:// davor wird die Seite selbst geprüft. Mit einem Anschluss dahinter, zum Beispiel nas:22, nur dieser." }
    }
}
