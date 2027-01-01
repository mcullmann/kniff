import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: ""
    readonly property date jetzt: karte.zeit.jetzt
    // Ohne eigenen Tag zählt das Widget bis Neujahr.
    readonly property bool eigen: karte.o.tag !== ""
    readonly property string tag: eigen ? (karte.o.jaehrlich ? naechster(karte.o.tag) : karte.o.tag) : (jetzt.getFullYear() + 1) + "-01-01"
    readonly property int n: Worte.tageBis(jetzt, Worte.ausSchluessel(tag))
    function naechster(s) {
        const t = Worte.ausSchluessel(s);
        if (isNaN(t.getTime())) return s;
        for (let j = Math.max(jetzt.getFullYear(), t.getFullYear()), ende = j + 9; j < ende; j++) {
            const d = new Date(j, t.getMonth(), t.getDate());
            if (Worte.tageBis(jetzt, d) >= 0) return Worte.schluessel(d);
        }
        return s;
    }
    readonly property string einheit: n === 0 ? "tage" : karte.o.einheit
    // Tage von Montag bis Freitag zwischen heute und dem Ziel
    readonly property int zahl: {
        const a = Math.abs(n);
        if (einheit === "wochen") return Math.floor(a / 7);
        if (einheit !== "arbeit") return a;
        const start = n > 0 ? jetzt : Worte.ausSchluessel(tag), rest = a % 7;
        let z = Math.floor(a / 7) * 5;
        for (let i = 1; i <= rest; i++) { const w = (start.getDay() + i) % 7; if (w !== 0 && w !== 6) z++; }
        return z;
    }
    readonly property string mass: einheit === "wochen" ? (zahl === 1 ? "Woche " : "Wochen ") + (Math.abs(n) % 7 ? "und " + Math.abs(n) % 7 + (Math.abs(n) % 7 === 1 ? " Tag " : " Tage ") : "")
                                 : (einheit === "arbeit" ? (zahl === 1 ? "Wochentag " : "Wochentage ") : zahl === 1 ? "Tag " : "Tage ")
    readonly property string worauf: eigen ? karte.o.titel || Worte.ausSchluessel(tag).toLocaleDateString(Qt.locale("de_DE"), "d. MMMM") : "Neujahr"
    spacing: 8
    RowLayout {
        visible: !feld.karte.einstellen
        spacing: 14
        Schrift { text: feld.n === 0 ? "🎉" : feld.zahl; font.pixelSize: 46; font.weight: Font.Light; color: Thema.akzent }
        ColumnLayout {
            spacing: 0
            Schrift { Layout.fillWidth: true; Layout.rightMargin: feld.karte.knopfplatz; text: feld.n === 0 ? feld.worauf : feld.mass + (feld.n > 0 ? "bis " : "seit ") + feld.worauf; font.weight: Font.DemiBold; wrapMode: Text.Wrap }
            Schrift { Layout.fillWidth: true; text: feld.n === 0 ? "Heute ist es so weit!" : Worte.ausSchluessel(feld.tag).toLocaleDateString(Qt.locale("de_DE"), "dddd, d. MMMM yyyy"); color: Thema.neben; font.pixelSize: 12; elide: Text.ElideRight }
        }
    }
    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 6
        Eingabe { Layout.fillWidth: true; placeholderText: "Worauf freust du dich?"; Component.onCompleted: text = feld.karte.o.titel; onTextEdited: feld.karte.setze("titel", text) }
        Eingabe {
            id: wann
            Layout.fillWidth: true
            placeholderText: "Datum, zum Beispiel 24.12."
            Component.onCompleted: if (feld.eigen) text = Qt.formatDate(Worte.ausSchluessel(feld.tag), "dd.MM.yyyy")
            onTextEdited: { const t = Worte.lies(text, feld.jetzt); if (t || text === "") feld.karte.setze("tag", t); }
        }
        Umschalter { text: "Jedes Jahr"; checked: feld.karte.o.jaehrlich; onToggled: feld.karte.setze("jaehrlich", checked) }
        Schrift { visible: wann.text !== "" && Worte.lies(wann.text, feld.jetzt) === ""; text: "Bitte so schreiben: 24.12.2027"; font.pixelSize: 12; color: Thema.neben }
    }
}
