import QtQuick
import QtQuick.Layouts
import "Masse.js" as Masse

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Umrechnen"
    readonly property string art: Masse.ARTEN[karte.o.was] ? karte.o.was : "laenge"
    readonly property var kurse: karte.daten.kurse || null
    readonly property var einheiten: Masse.einheiten(art, kurse)
    readonly property string von: gibt(karte.o.von) ? karte.o.von : einheiten.length ? einheiten[0].kennung : ""
    readonly property string nach: gibt(karte.o.nach) ? karte.o.nach : einheiten.length > 1 ? einheiten[1].kennung : ""
    function gibt(k) { return einheiten.some(e => e.kennung === k); }
    readonly property real wert: Masse.lies(eingabe.text)
    readonly property string ergebnis: Masse.schreibe(Masse.rechne(art, wert, von, nach, kurse), karte.o.stellen)
    component Einheit: Auswahl {
        property string ist
        property string was
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        model: feld.einheiten
        textRole: "text"
        currentIndex: feld.einheiten.findIndex(e => e.kennung === ist)
        onActivated: i => feld.karte.setze(was, feld.einheiten[i].kennung)
    }
    spacing: 8
    Auswahl {
        readonly property var arten: Object.keys(Masse.ARTEN)
        Layout.fillWidth: true
        Accessible.name: "Was umrechnen"
        model: arten.map(a => Masse.ARTEN[a][0])
        currentIndex: arten.indexOf(feld.art)
        onActivated: i => feld.karte.setze("was", arten[i])
    }
    Eingabe { id: eingabe; Layout.fillWidth: true; text: "1"; font.pixelSize: 20; inputMethodHints: Qt.ImhFormattedNumbersOnly; Accessible.name: "Wert" }
    RowLayout {
        spacing: 4
        Einheit { ist: feld.von; was: "von"; Accessible.name: "Von" }
        Bildknopf { bild: "vor"; groesse: 16; padding: 6; text: "Tauschen"; onClicked: { const v = feld.von, n = feld.nach; feld.karte.setze("von", n); feld.karte.setze("nach", v); } }
        Einheit { ist: feld.nach; was: "nach"; Accessible.name: "Nach" }
    }
    Schrift { Layout.fillWidth: true; font.pixelSize: 24; font.weight: Font.Light; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 14; text: feld.ergebnis || (feld.art === "geld" && !feld.kurse ? (feld.karte.daten.fehler ? "" : "Hole die Kurse …") : "Schreibe oben eine Zahl.") }
    Schrift { visible: feld.art === "geld" && !!feld.karte.daten.tag; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Kurse der Europäischen Zentralbank vom " + (feld.karte.daten.tag || "").split("-").reverse().join(".") + ". Banken rechnen etwas anders." }
}
