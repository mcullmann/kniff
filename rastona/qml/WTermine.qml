import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Nächste Termine"
    readonly property string stunde: Qt.formatDateTime(karte.zeit.jetzt, "yyyy-MM-ddTHH:mm")
    property int mehr: 0
    readonly property int anzahl: (karte.viel ? 40 : karte.o.anzahl) + mehr
    readonly property string grenze: { const d = Worte.ausSchluessel(karte.zeit.heute); d.setDate(d.getDate() + karte.o.tage); return Worte.schluessel(d); }
    readonly property var kommend: karte.zeit.termine.filter(t => t.tag <= grenze && (karte.o.ganztag || t.uhr !== "")).filter(t => t.letzter > karte.zeit.heute || t.letzter === karte.zeit.heute && (t.uhr === "" || t.tag < karte.zeit.heute || (t.ende || t.uhr) >= stunde.slice(11)))
    spacing: 8
    KalenderTipp { karte: feld.karte; passt: !karte.einstellen && Widgets.kalender.length === 0 && Widgets.anzahl.length > 0 && !Widgets.gibtEs("kalender") }   // dort steht er schon
    Schrift { visible: !feld.karte.einstellen && feld.kommend.length === 0; text: "Nichts geplant."; color: Thema.neben }
    Repeater {
        model: feld.karte.einstellen ? [] : feld.kommend.slice(0, feld.anzahl)
        ColumnLayout {
            id: eintrag
            required property var modelData
            required property int index
            // Was schon läuft, steht bei heute.
            readonly property string tag: modelData.tag < feld.karte.zeit.heute ? feld.karte.zeit.heute : modelData.tag
            readonly property string davor: index ? (feld.kommend[index - 1].tag < feld.karte.zeit.heute ? feld.karte.zeit.heute : feld.kommend[index - 1].tag) : ""
            spacing: 4
            Schrift { visible: eintrag.tag !== eintrag.davor; text: Worte.tagname(eintrag.tag, feld.karte.zeit.jetzt); font.pixelSize: 12; color: Thema.neben }
            Terminzeile { t: eintrag.modelData; tag: eintrag.tag; Layout.fillWidth: true }
        }
    }
    Knopf { visible: !feld.karte.einstellen && feld.kommend.length > feld.anzahl; text: "Mehr zeigen"; padding: 5; onClicked: feld.mehr += 10 }
    Loader { Layout.fillWidth: true; visible: active; active: feld.karte.einstellen; sourceComponent: KalenderListe {} }
}
