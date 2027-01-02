import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

// Haushaltskasse: Beträge in Cent, damit sich nichts verrechnet.
ColumnLayout {
    id: feld
    required property var karte
    readonly property var o: karte.o
    readonly property string titel: "Haushaltskasse"
    readonly property string heute: karte.zeit.heute
    // Erster Tag des laufenden Kassenmonats und der des nächsten
    readonly property string von: { const d = Worte.ausSchluessel(heute); return Worte.schluessel(new Date(d.getFullYear(), d.getMonth() - (d.getDate() < o.beginn ? 1 : 0), o.beginn)); }
    readonly property string bis: { const d = Worte.ausSchluessel(von); return Worte.schluessel(new Date(d.getFullYear(), d.getMonth() + 1, d.getDate())); }
    readonly property string davor: { const d = Worte.ausSchluessel(von); return Worte.schluessel(new Date(d.getFullYear(), d.getMonth() - 1, d.getDate())); }
    readonly property var diesen: o.posten.filter(p => p.tag >= von && p.tag < bis)
    readonly property int festes: o.fest.reduce((s, p) => s + p.cent, 0)
    function summe(l) { return l.reduce((s, p) => s + p.cent, 0); }
    readonly property int uebrig: { const l = o.posten.filter(p => p.tag >= davor && p.tag < von); return o.uebrig && l.length ? Math.max(0, o.budget - festes - summe(l)) : 0; }
    readonly property int haben: o.budget + uebrig - festes
    readonly property int weg: summe(diesen)
    readonly property int rest: haben - weg
    readonly property int tage: Worte.tageBis(Worte.ausSchluessel(heute), Worte.ausSchluessel(bis))
    readonly property color warnung: Thema.text.hslLightness > .5 ? "#ff8f80" : "#b3261e"
    property string topf: ""
    property string hinweis: ""
    function geld(c) { return Worte.betrag(c) + " " + o.waehrung; }
    function dazu() {
        // „12,50 Brot“: vorn der Betrag, dahinter, wofür es war
        const m = /^\s*([\d.,']+)\s*[€$£]?\s*(.*)$/.exec(eingabe.text), c = m ? Worte.cent(m[1]) : null;
        if (!c) { hinweis = "Bitte zuerst den Betrag schreiben, zum Beispiel: 12,50 Brot"; return; }
        karte.setze("posten", o.posten.concat([{ cent: c, tag: heute, topf: topf, text: m[2].trim() }]));
        eingabe.text = hinweis = "";
    }
    spacing: 8
    component Balken: Rectangle {
        property real teil: 0
        Layout.fillWidth: true
        implicitHeight: 8; radius: 4; color: Qt.alpha(Thema.text, .14)
        Rectangle { height: 8; radius: 4; width: parent.width * Math.max(0, Math.min(1, parent.teil)); color: parent.teil > .9 ? feld.warnung : Thema.akzent; Behavior on width { NumberAnimation { duration: Thema.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } } }
    }
    component Betrag: Eingabe { property int cent: 0; signal fertig(int c); topPadding: 6; bottomPadding: 6; horizontalAlignment: Text.AlignRight; Component.onCompleted: text = cent ? Worte.betrag(cent) : ""; onEditingFinished: { const c = text.trim() === "" ? 0 : Worte.cent(text); if (c === null) text = cent ? Worte.betrag(cent) : ""; else if (c !== cent) fertig(c); } }

    // ---- Anfang: eine einzige Frage
    Schrift { visible: feld.o.budget === 0 && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Wie viel Geld hast du im Monat zum Ausgeben?" }
    RowLayout {
        visible: feld.o.budget === 0 && !feld.karte.einstellen
        Eingabe { id: erstes; Layout.fillWidth: true; placeholderText: "Zum Beispiel 400"; Accessible.name: "Geld im Monat"; onAccepted: los.clicked() }
        Knopf { id: los; betont: true; text: "Los"; enabled: !!Worte.cent(erstes.text); onClicked: if (enabled) feld.karte.setze("budget", Worte.cent(erstes.text)) }
    }

    // ---- Was noch da ist
    ColumnLayout {
        visible: feld.o.budget > 0 && !feld.karte.einstellen
        spacing: 4
        Schrift { text: feld.geld(feld.rest); font.pixelSize: 30; font.weight: Font.Light; color: feld.rest < 0 ? feld.warnung : Thema.text }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: feld.rest < 0 ? "Mehr ausgegeben, als da war." : feld.tage <= 1 ? "sind heute noch da." : "sind noch da für " + feld.tage + " Tage, also " + feld.geld(Math.floor(feld.rest / feld.tage / 100) * 100) + " am Tag." }
        Balken { Layout.topMargin: 4; teil: feld.haben > 0 ? feld.weg / feld.haben : 1 }
    }
    Repeater {
        model: feld.karte.einstellen || feld.o.budget === 0 ? 0 : feld.o.toepfe.length
        ColumnLayout {
            id: t
            required property int index
            readonly property var d: feld.o.toepfe[index] || ({ text: "", grenze: 0 })
            readonly property int weg: feld.summe(feld.diesen.filter(p => p.topf === d.text))
            visible: d.grenze > 0 || weg > 0
            spacing: 2
            RowLayout {
                Schrift { Layout.fillWidth: true; text: t.d.text; font.pixelSize: 13; elide: Text.ElideRight }
                Schrift { text: t.d.grenze > 0 ? feld.geld(t.weg) + " von " + feld.geld(t.d.grenze) : feld.geld(t.weg); font.pixelSize: 13; color: t.d.grenze > 0 && t.weg > t.d.grenze ? feld.warnung : Thema.neben }
            }
            Balken { visible: t.d.grenze > 0; implicitHeight: 5; teil: t.d.grenze > 0 ? t.weg / t.d.grenze : 0 }
        }
    }
    RowLayout {
        visible: feld.o.budget > 0 && !feld.karte.einstellen
        Eingabe { id: eingabe; Layout.fillWidth: true; placeholderText: "Ausgegeben: 12,50 Brot"; Accessible.name: "Neue Ausgabe"; onAccepted: feld.dazu() }
        Bildknopf { bild: "plus"; groesse: 16; text: "Eintragen"; enabled: eingabe.text.trim() !== ""; opacity: enabled ? 1 : .4; onClicked: feld.dazu() }
    }
    Flow {
        visible: feld.o.budget > 0 && !feld.karte.einstellen && feld.o.toepfe.length > 0
        Layout.fillWidth: true
        spacing: 6
        Repeater { model: feld.o.toepfe.map(t => t.text); Knopf { required property string modelData; text: modelData; padding: 4; leftPadding: 8; rightPadding: 8; betont: feld.topf === modelData; onClicked: feld.topf = feld.topf === modelData ? "" : modelData } }
    }
    Schrift { visible: text !== "" && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: feld.warnung; text: feld.hinweis }
    Repeater {
        model: feld.karte.einstellen ? [] : feld.diesen.slice(-(feld.karte.viel ? 40 : feld.o.letzte) || feld.diesen.length).reverse()
        RowLayout {
            id: p
            required property var modelData
            spacing: 8
            HoverHandler { id: maus }
            Schrift { Layout.preferredWidth: 42; text: Worte.kurzdatum(Worte.ausSchluessel(p.modelData.tag), false); font.pixelSize: 13; color: Thema.neben }
            Schrift { Layout.fillWidth: true; text: p.modelData.text || p.modelData.topf || "Ausgabe"; font.pixelSize: 13; elide: Text.ElideRight }
            Schrift { text: feld.geld(p.modelData.cent); font.pixelSize: 13 }
            Sicher { opacity: maus.hovered || fragt ? 1 : 0; text: "Entfernen"; onJa: { const i = feld.o.posten.findIndex(x => JSON.stringify(x) === JSON.stringify(p.modelData)); feld.karte.setze("posten", feld.o.posten.filter((x, j) => j !== i)); } }
        }
    }

    // ---- Einstellen
    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 6
        RowLayout { Schrift { Layout.fillWidth: true; text: "Geld im Monat" } Betrag { Layout.preferredWidth: 110; cent: feld.o.budget; Accessible.name: "Geld im Monat"; onFertig: c => feld.karte.setze("budget", c) } }
        Schrift { Layout.topMargin: 4; Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Töpfe: Wofür gibst du Geld aus? Eine Grenze ist möglich."; font.pixelSize: 13; color: Thema.neben }
        Repeater {
            model: feld.o.toepfe.length
            RowLayout {
                id: tz
                required property int index
                readonly property var d: feld.o.toepfe[index] || ({ text: "", grenze: 0 })
                spacing: 4
                Schrift { Layout.fillWidth: true; text: tz.d.text; elide: Text.ElideRight }
                Betrag { Layout.preferredWidth: 90; cent: tz.d.grenze; placeholderText: "ohne"; Accessible.name: "Grenze für " + tz.d.text; onFertig: c => feld.karte.setze("toepfe", feld.o.toepfe.map((t, i) => i === tz.index ? { text: t.text, grenze: c } : t)) }
                Sicher { text: "Entfernen"; onJa: feld.karte.setze("toepfe", feld.o.toepfe.filter((t, i) => i !== tz.index)) }
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Repeater { model: ["Essen", "Kleidung", "Freizeit", "Auto", "Geschenke"].filter(n => !feld.o.toepfe.some(t => t.text === n)); Knopf { required property string modelData; text: "+ " + modelData; padding: 4; leftPadding: 8; rightPadding: 8; onClicked: feld.karte.setze("toepfe", feld.o.toepfe.concat([{ text: modelData, grenze: 0 }])) } }
        }
        Eingabe { Layout.fillWidth: true; topPadding: 6; bottomPadding: 6; placeholderText: "Eigener Topf"; onAccepted: { const t = text.trim(); if (t && !feld.o.toepfe.some(x => x.text === t)) feld.karte.setze("toepfe", feld.o.toepfe.concat([{ text: t, grenze: 0 }])); text = ""; } }
        Schrift { Layout.topMargin: 4; Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Geht jeden Monat von allein weg, zum Beispiel: 30 Handy"; font.pixelSize: 13; color: Thema.neben }
        Repeater {
            model: feld.o.fest.length
            RowLayout {
                id: fz
                required property int index
                readonly property var d: feld.o.fest[index] || ({ text: "", cent: 0 })
                Schrift { Layout.fillWidth: true; text: fz.d.text; elide: Text.ElideRight }
                Schrift { text: feld.geld(fz.d.cent); color: Thema.neben }
                Sicher { text: "Entfernen"; onJa: feld.karte.setze("fest", feld.o.fest.filter((t, i) => i !== fz.index)) }
            }
        }
        Eingabe { Layout.fillWidth: true; topPadding: 6; bottomPadding: 6; placeholderText: "Betrag und Name"; Accessible.name: "Feste Ausgabe"; onAccepted: { const m = /^\s*([\d.,']+)\s*[€$£]?\s*(.+)$/.exec(text), c = m ? Worte.cent(m[1]) : null; if (c) { feld.karte.setze("fest", feld.o.fest.concat([{ text: m[2].trim(), cent: c }])); text = ""; } } }
        Knopf { visible: feld.o.posten.length > 0; padding: 6; bild: "runterladen"; text: "Alle Ausgaben als Tabelle"; onClicked: Widgets.ausgabenAlsDatei(feld.karte.kennung) }
    }
}
