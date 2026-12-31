import QtQuick

// Anfassen und ziehen: überall zum Verschieben ("lrou"), an einer Kante ("r") oder Ecke ("ru") für die Größe. Rechtsklick öffnet das Menü.
MouseArea {
    id: griffe
    required property var karte
    required property var halter
    readonly property bool fest: Widgets.allgemein.festgestellt
    property string seiten: "lrou"
    property point start
    property bool los: false
    cursorShape: fest ? Qt.ArrowCursor : seiten === "lrou" ? (los ? Qt.ClosedHandCursor : Qt.ArrowCursor)
        : seiten.length === 1 ? (seiten === "l" || seiten === "r" ? Qt.SizeHorCursor : Qt.SizeVerCursor) : seiten === "lo" || seiten === "ru" ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor
    acceptedButtons: Qt.LeftButton | Qt.RightButton
    preventStealing: true
    onPressed: e => { K.klappe_zu(); start = K.mausort(); los = false; }
    onPositionChanged: e => {
        if (griffe.fest || !(e.buttons & Qt.LeftButton)) return;
        const p = K.mausort();
        if (!los && Math.abs(p.x - start.x) + Math.abs(p.y - start.y) < 6) return;
        if (!los) griffe.halter.fassAn(seiten);
        los = true;
        griffe.halter.zieh(p.x - start.x, p.y - start.y, p, e.modifiers & Qt.AltModifier);
    }
    onReleased: { if (los) griffe.halter.lassLos(); los = false; }
    onCanceled: { if (los) griffe.halter.lassLos(); los = false; }
    onClicked: e => { if (e.button === Qt.RightButton) griffe.menue(); }
    // Ein Doppelklick auf eine Kante gibt ihr die Größe von allein zurück.
    onDoubleClicked: e => { if (seiten !== "lrou" && !griffe.fest) Widgets.lege(griffe.karte.kennung, { kbreite: seiten.match(/[lr]/) ? 0 : griffe.karte.o.kbreite, khoehe: seiten.match(/[ou]/) ? 0 : griffe.karte.o.khoehe }); }
    function menue() {
        const k = karte, i = k.kennung, ort = k.o.ebene === "platz" ? (k.o.oben ? "oben" : k.o.ecke[0] === "l" ? "links" : "rechts") : k.o.ebene, p = K.mausort();
        K.menueGezeigt({ zeilen: [
            { name: "Einstellen", bild: "zahnrad", tun: () => k.einstellen = true },
            { trenner: true },
            { name: "Hinter den Fenstern", bild: "stapel", haken: ort === "tisch", tun: () => Widgets.docke(i, "tisch") },
            { name: "Immer im Vordergrund", bild: "fenster", haken: ort === "vorn", tun: () => Widgets.docke(i, "vorn") },
            { name: "Am linken Rand, Fenster daneben", bild: "zurueck", haken: ort === "links", tun: () => Widgets.docke(i, "links") },
            { name: "Am rechten Rand, Fenster daneben", bild: "vor", haken: ort === "rechts", tun: () => Widgets.docke(i, "rechts") },
            { name: "Am oberen Rand, Fenster darunter", bild: "hoch", haken: ort === "oben", tun: () => Widgets.docke(i, "oben") },
            { trenner: true },
            ...Widgets.schirme.map(s => ({ name: s.text, bild: "monitor", haken: s.name === Widgets.schirmVon(i), tun: () => Widgets.aufSchirm(i, s.name) })),
            ...(Widgets.schirme.length ? [{ trenner: true }] : []),
            { name: "Größe wieder von allein", bild: "widerruf", aktiv: k.o.kbreite > 0 || k.o.khoehe > 0, tun: () => Widgets.lege(i, { kbreite: 0, khoehe: 0 }) },
            { name: "Alle Widgets festhalten", bild: "schloss", haken: griffe.fest, tun: () => Widgets.allgemeinSetzen("festgestellt", !griffe.fest) },
            { name: "Widget hinzufügen …", bild: "plus", tun: () => Widgets.waehleFuerTisch() },
            { trenner: true },
            { name: K.allein ? "Nur noch in der Übersicht zeigen" : "Nur noch hinter der Uhr zeigen", bild: "uhr", tun: () => Widgets.docke(i, "") },
            { name: "Widget löschen", bild: "muell", tun: () => Widgets.weg(i) }] }, p.x, p.y);
    }
}
