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
    readonly property string tag: eigen ? karte.o.tag : (jetzt.getFullYear() + 1) + "-01-01"
    readonly property int n: Worte.tageBis(jetzt, Worte.ausSchluessel(tag))
    readonly property string worauf: eigen ? karte.o.titel || Worte.ausSchluessel(tag).toLocaleDateString(Qt.locale("de_DE"), "d. MMMM") : "Neujahr"
    spacing: 8
    RowLayout {
        visible: !feld.karte.einstellen
        spacing: 14
        Schrift { text: feld.n === 0 ? "🎉" : Math.abs(feld.n); font.pixelSize: 46; font.weight: Font.Light; color: Thema.akzent }
        ColumnLayout {
            spacing: 0
            Schrift { Layout.fillWidth: true; Layout.rightMargin: 24; text: feld.n === 0 ? feld.worauf : (Math.abs(feld.n) === 1 ? "Tag " : "Tage ") + (feld.n > 0 ? "bis " : "seit ") + feld.worauf; font.weight: Font.DemiBold; wrapMode: Text.Wrap }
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
        Schrift { visible: wann.text !== "" && Worte.lies(wann.text, feld.jetzt) === ""; text: "Bitte so schreiben: 24.12.2027"; font.pixelSize: 12; color: Thema.neben }
    }
}
