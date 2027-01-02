import QtQuick
import QtQuick.Layouts
import "Laden.js" as Laden

ColumnLayout {
    id: feld
    required property var karte
    readonly property var liste: karte.o.liste.map((a, i) => ({ text: a.text, fertig: a.fertig, nr: i }))
    readonly property var offen: liste.filter(a => !a.fertig)
    readonly property var drin: liste.filter(a => a.fertig)
    readonly property string titel: "Einkaufszettel" + (offen.length ? " (" + offen.length + ")" : "")
    readonly property var gruppen: karte.o.regale ? Laden.ordne(offen) : [{ regal: "", liste: offen }]
    readonly property var vorschlaege: karte.o.oft.filter(v => !liste.some(a => a.text.toLowerCase() === v.text.toLowerCase())).sort((a, b) => b.zahl - a.zahl).slice(0, karte.o.vorschlaege)
    function rein(text) {
        const neu = text.split(/[,;\n]/).map(t => t.trim()).filter(t => t && !karte.o.liste.some(a => !a.fertig && a.text.toLowerCase() === t.toLowerCase()));
        if (neu.length) karte.setze("liste", karte.o.liste.concat(neu.map(t => ({ text: t, fertig: false }))));
    }
    function hake(nr, an) { karte.setze("liste", karte.o.liste.map((a, i) => i === nr ? { text: a.text, fertig: an } : a)); }
    // Was im Wagen lag, wird beim nächsten Mal vorgeschlagen.
    function raeumeWeg() {
        const oft = karte.o.oft.map(v => ({ text: v.text, zahl: v.zahl }));
        for (const a of drin) { const v = oft.find(v => v.text.toLowerCase() === a.text.toLowerCase()); if (v) v.zahl++; else oft.push({ text: a.text, zahl: 1 }); }
        karte.setze("oft", oft.sort((a, b) => b.zahl - a.zahl).slice(0, 200));
        karte.setze("liste", karte.o.liste.filter(a => !a.fertig));
    }
    component Posten: RowLayout {
        id: p
        required property var modelData
        spacing: 8
        HoverHandler { id: maus }
        Kaestchen { an: p.modelData.fertig; name: p.modelData.text; onGetippt: feld.hake(p.modelData.nr, !p.modelData.fertig) }
        Schrift { Layout.fillWidth: true; text: p.modelData.text; wrapMode: Text.Wrap; font.strikeout: p.modelData.fertig; opacity: p.modelData.fertig ? .55 : 1; TapHandler { onTapped: feld.hake(p.modelData.nr, !p.modelData.fertig) } }
        Bildknopf { opacity: maus.hovered || activeFocus ? 1 : 0; bild: "zu"; groesse: 12; padding: 6; text: "Entfernen"; onClicked: feld.karte.setze("liste", feld.karte.o.liste.filter((a, i) => i !== p.modelData.nr)) }
    }
    spacing: 4
    Eingabe { Layout.fillWidth: true; placeholderText: "Was fehlt? Milch, Brot, …"; onAccepted: { feld.rein(text); text = ""; } }
    Flow {
        visible: feld.vorschlaege.length > 0
        Layout.fillWidth: true
        spacing: 6
        Repeater { model: feld.vorschlaege; Knopf { required property var modelData; text: "+ " + modelData.text; padding: 4; leftPadding: 8; rightPadding: 8; onClicked: feld.rein(modelData.text) } }
    }
    Repeater {
        model: feld.gruppen
        ColumnLayout {
            id: g
            required property var modelData
            spacing: 2
            Schrift { visible: g.modelData.regal !== "" && feld.offen.length > 3; Layout.topMargin: 4; text: g.modelData.regal; font.pixelSize: 13; color: Thema.neben }
            Repeater { model: g.modelData.liste; Posten {} }
        }
    }
    Schrift { visible: feld.drin.length > 0; Layout.topMargin: 4; text: "Schon im Wagen"; font.pixelSize: 13; color: Thema.neben }
    Repeater { model: feld.drin; Posten {} }
    Flow {
        visible: feld.liste.length > 0
        Layout.fillWidth: true
        spacing: 6
        Knopf { visible: feld.drin.length > 0; padding: 6; bild: "haken"; text: "Eingekauft"; onClicked: feld.raeumeWeg() }
        Knopf { visible: feld.offen.length > 0; padding: 6; bild: "handy"; text: "Aufs Handy"; onClicked: Widgets.alsCode(feld.gruppen.reduce((l, g) => l.concat(g.liste.map(a => "- " + a.text)), []).join("\n")) }
    }
}
