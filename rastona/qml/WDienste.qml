import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property var liste: karte.o.liste
    readonly property var lage: karte.daten.lage || ({})
    readonly property var kaputt: karte.daten.kaputt || []
    readonly property bool da: "kaputt" in karte.daten
    readonly property string titel: !da || karte.einstellen ? "Dienste" : kaputt.length === 0 ? "Alle Dienste laufen" : kaputt.length === 1 ? "Ein Dienst ist ausgefallen" : kaputt.length + " Dienste sind ausgefallen"
    readonly property var worte: ({ active: "läuft", inactive: "aus", failed: "ausgefallen", activating: "startet", deactivating: "hält an", reloading: "lädt neu", fehlt: "gibt es nicht" })
    function kurz(n) { return n.replace(/\.service$/, ""); }
    function dazu() {
        let t = was.text.trim();
        if (!/^[\w@.:\\-]+$/.test(t)) return;
        if (!/\.[a-z]+$/.test(t)) t += ".service";
        const b = eigene.checked ? "user" : "system";
        if (!liste.some(z => z.ziel === t && z.bereich === b)) karte.setze("liste", liste.concat([{ ziel: t, bereich: b }]));
        was.text = "";
    }
    component Dienst: RowLayout {
        id: d
        property string ziel
        property string bereich
        property string zustand
        spacing: 8
        HoverHandler { id: maus }
        Rectangle { implicitWidth: 12; implicitHeight: 12; radius: 6; color: d.zustand === "active" ? "#2ba56b" : ["failed", "fehlt"].includes(d.zustand) ? "#e0533d" : Qt.alpha(Thema.text, .35) }
        Schrift { Layout.fillWidth: true; text: feld.kurz(d.ziel); elide: Text.ElideMiddle }
        Schrift { visible: !feld.karte.einstellen; text: (feld.worte[d.zustand] || d.zustand) + (d.bereich === "user" ? ", eigener" : ""); font.pixelSize: 13; color: Thema.neben }
        Bildknopf { visible: !feld.karte.einstellen && d.zustand !== "fehlt"; opacity: maus.hovered || activeFocus ? 1 : 0; bild: "neustart"; groesse: 14; padding: 6; text: feld.kurz(d.ziel) + " neu starten"; onClicked: Widgets.dienstNeu(d.ziel, d.bereich) }
        Sicher { visible: feld.karte.einstellen; text: "Entfernen"; onJa: feld.karte.setze("liste", feld.liste.filter(z => z.ziel !== d.ziel || z.bereich !== d.bereich)) }
    }
    spacing: 4
    Repeater { model: feld.karte.einstellen ? [] : feld.kaputt; Dienst { required property var modelData; ziel: modelData.ziel; bereich: modelData.bereich; zustand: "failed" } }
    Repeater { model: feld.liste.filter(z => feld.karte.einstellen || !feld.kaputt.some(k => k.ziel === z.ziel && k.bereich === z.bereich)); Dienst { required property var modelData; ziel: modelData.ziel; bereich: modelData.bereich; zustand: feld.lage[modelData.bereich + ":" + modelData.ziel] || "" } }
    Schrift { visible: feld.da && feld.liste.length === 0 && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Fällt etwas aus, steht es hier. Bestimmte Dienste merkst du dir hinter dem Zahnrad." }
    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 6
        Eingabe { id: was; Layout.fillWidth: true; placeholderText: "Name, zum Beispiel ssh oder docker"; Accessible.name: "Dienst"; onAccepted: feld.dazu() }
        Umschalter { id: eigene; text: "Dienst deines Kontos (--user)" }
        Knopf { betont: true; text: "Hinzufügen"; enabled: was.text.trim() !== ""; onClicked: feld.dazu() }
    }
}
