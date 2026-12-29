import QtQuick
import "Lage.js" as Lage

// Rechnet, wo ein Widget außerhalb der Fläche hinter der Uhr liegt, und führt es beim Ziehen. Gilt für den Schreibtisch wie für eigene Fenster.
Item {
    id: platz
    required property var karte
    property var gemerkt: null          // Platz von allein, solange niemand das Widget verschoben hat
    property var stapel: null           // y und h, wenn sich mehrere am selben Rand den Platz teilen
    property var andere: () => []       // Rechtecke, an denen es einrasten kann
    property var schirme: K.lage.tisch
    readonly property int haupt: K.lage.schirmnr
    readonly property var o: karte.o
    readonly property var frei: (schirme.find(s => s.name === o.schirm) || schirme[haupt] || schirme[0]).frei
    // Zum Einstellen braucht auch ein kleines Widget Platz.
    readonly property int breite: Math.min(frei.width, karte.einstellen ? Math.max(o.kbreite || Widgets.allgemein.breite, 320) : o.kbreite || (Widgets.breit.length && karte.art === "dateien" && o.zwei && !o.unter ? Math.max(500, Widgets.allgemein.breite) : Widgets.allgemein.breite))
    // Was höher wäre als der Bildschirm, bekommt dessen Höhe und lässt sich rollen.
    readonly property int hoehe: Math.min(frei.height, o.khoehe && !karte.einstellen ? o.khoehe : karte.inhaltshoehe)
    readonly property rect wunsch: Lage.platz(o, breite, hoehe, schirme, haupt)
    readonly property int festhoehe: stapel && stapel.h < hoehe ? stapel.h : o.khoehe && !karte.einstellen || karte.inhaltshoehe > frei.height ? hoehe : 0
    property var zug: null              // Rechteck, solange gezogen wird
    readonly property rect ort: zug ? zug.r : o.ecke === "" && gemerkt ? gemerkt : stapel ? Qt.rect(wunsch.x, stapel.y, wunsch.width, stapel.h) : wunsch

    function fassAn(seiten) {
        // Eine Abschrift: ort selbst liefe beim Ziehen mit.
        const r = Qt.rect(ort.x, ort.y, ort.width, ort.height);
        zug = { r: r, start: r, seiten: seiten, rand: "" };
        karte.gezogen = true;
    }
    function zieh(dx, dy, maus, frei) {
        const alle = zug.seiten === "lrou", s = Lage.schirmVon(maus.x, maus.y, schirme, haupt), a = zug.start;
        let r = alle ? Qt.rect(a.x + dx, a.y + dy, a.width, a.height) : Lage.zieh(a, zug.seiten, dx, dy, 140, 60);
        // Mit Alt rastet nichts ein, und nur die Maus selbst dockt an. Sonst genügt es, den Rand zu berühren.
        const rand = !alle ? "" : Lage.randVon(frei ? Qt.rect(s.echtx + 99, r.y, 1, 1) : r, maus, s, schirme);
        if (!frei) r = Lage.raste(r, zug.seiten, Lage.linien(andere(), s.frei, Widgets.allgemein.abstand));
        if (rand !== zug.rand || rand) K.zeigeKante(rand ? { x: rand === "links" ? s.frei.x : s.frei.x + s.frei.width - a.width - 16, y: s.frei.y, width: a.width + 16, height: s.frei.height } : null);
        zug = Object.assign({}, zug, { r: r, rand: rand, schirm: s.name });
    }
    function lassLos() {
        const z = zug, neu = Lage.ecke(z.r, schirme, haupt);
        K.zeigeKante(null);
        karte.gezogen = false;
        if (z.rand) {
            Widgets.lege(karte.kennung, { schirm: z.schirm });
            Widgets.docke(karte.kennung, z.rand);
            // Auf der Höhe, auf der es losgelassen wurde; andere am selben Rand machen Platz.
            const f = Lage.schirmVon(z.r.x + z.r.width / 2, z.r.y + z.r.height / 2, schirme, haupt).frei;
            Widgets.lege(karte.kennung, { dy: Math.max(8, Math.round(z.r.y - f.y)) });
        } else {
            if (z.seiten.match(/[lr]/) && z.seiten !== "lrou") neu.kbreite = Math.round(z.r.width);
            if (z.seiten.match(/[ou]/) && z.seiten !== "lrou") neu.khoehe = Math.round(z.r.height);
            // Vom Rand weggezogen, macht es dort keinen Platz mehr frei.
            if (z.seiten === "lrou" && o.ebene === "platz" && neu.dx > 30) neu.ebene = "vorn";
            Widgets.lege(karte.kennung, neu);
        }
        zug = null;
    }
    onOrtChanged: if (!zug) Widgets.merkeMass(karte.kennung, ort.width, ort.height)
}
