import QtQuick
import "Lage.js" as Lage

// Rechnet, wo ein Widget außerhalb der Fläche hinter der Uhr liegt, und führt es beim Ziehen. Gilt für den Schreibtisch wie für eigene Fenster.
Item {
    id: platz
    required property var karte
    property var gemerkt: null          // Platz von allein, solange niemand das Widget verschoben hat
    property var stapel: null           // y und h (oben: x und b), wenn sich mehrere am selben Rand den Platz teilen
    property var andere: () => []       // Rechtecke, an denen es einrasten kann
    property var schirme: K.lage.tisch
    readonly property int haupt: K.lage.schirmnr
    readonly property var o: karte.o
    readonly property bool oben: o.ebene === "platz" && o.oben
    // Oben liegt es zwischen dem, was links und rechts angedockt ist.
    readonly property var zwischen: Lage.neben(schirme, Widgets.raender.filter(r => r.seite !== "oben"))
    readonly property var frei: (oben ? zwischen : schirme).find(s => s.name === o.schirm)?.frei || ((oben ? zwischen : schirme)[haupt] || schirme[0]).frei
    // Zum Einstellen braucht auch ein kleines Widget Platz.
    readonly property int vonAllein: Widgets.allgemein.breite * (karte.info.waechst === "bild" ? Math.max(1, o.zoom / 100) : 1)
    readonly property int breite: Math.min(frei.width, karte.einstellen ? Math.max(o.kbreite || Widgets.allgemein.breite, 320) : o.kbreite || (Widgets.breit.length && karte.art === "dateien" && o.zwei && !o.unter ? Math.max(500, Widgets.allgemein.breite) : vonAllein))
    // Was höher wäre als der Bildschirm, bekommt dessen Höhe und lässt sich rollen.
    // Oben bleibt den Fenstern mehr als die Hälfte; wer das Widget selbst größer zieht, bekommt etwas mehr.
    readonly property int hoechstens: oben && !karte.einstellen ? Math.round(frei.height * (o.khoehe ? .7 : .4)) : frei.height
    readonly property int hoehe: Math.min(hoechstens, o.khoehe && !karte.einstellen ? o.khoehe : karte.inhaltshoehe)
    readonly property rect wunsch: Lage.platz(o, breite, hoehe, oben ? zwischen : schirme, haupt)
    readonly property int festhoehe: stapel && stapel.h < hoehe ? stapel.h : o.khoehe && !karte.einstellen || karte.inhaltshoehe > hoechstens ? hoehe : 0
    property var zug: null              // Rechteck, solange gezogen wird
    readonly property rect ort: zug ? zug.r : o.ecke === "" && gemerkt ? gemerkt : stapel ? (oben ? Qt.rect(stapel.x, wunsch.y, stapel.b, wunsch.height) : Qt.rect(wunsch.x, stapel.y, wunsch.width, stapel.h)) : wunsch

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
        const rand = !alle ? "" : Lage.randVon(frei ? null : r, maus, s, schirme);
        if (!frei) r = Lage.raste(r, zug.seiten, Lage.linien(andere(), s.frei, Widgets.allgemein.abstand));
        if (rand !== zug.rand || rand) K.zeigeKante(rand === "oben" ? { x: s.frei.x, y: s.frei.y, width: s.frei.width, height: Math.min(a.height, Math.round(s.frei.height * .4)) + 16 } : rand ? { x: rand === "links" ? s.frei.x : s.frei.x + s.frei.width - a.width - 16, y: s.frei.y, width: a.width + 16, height: s.frei.height } : null);
        zug = Object.assign({}, zug, { r: r, rand: rand, schirm: s.name });
    }
    function lassLos() {
        const z = zug, neu = Lage.ecke(z.r, schirme, haupt);
        K.zeigeKante(null);
        karte.gezogen = false;
        if (z.rand) {
            // Dort, wo es losgelassen wurde; andere am selben Rand machen Platz.
            const f = (z.rand === "oben" ? zwischen : schirme).find(s => s.name === z.schirm).frei, l = Math.round(z.r.x - f.x), re = Math.round(f.x + f.width - z.r.x - z.r.width);
            // Ein einziger Aufruf: Zieht das Widget dabei in ein eigenes Fenster um, gibt es dieses Objekt danach nicht mehr.
            Widgets.dockeBei(karte.kennung, z.rand, z.schirm, z.rand === "oben" ? { ecke: l <= re ? "lo" : "ro", dx: Math.max(8, Math.min(l, re)) } : { dy: Math.max(8, Math.round(z.r.y - f.y)) });
        } else {
            if (z.seiten.match(/[lr]/) && z.seiten !== "lrou") neu.kbreite = Math.round(z.r.width);
            if (z.seiten.match(/[ou]/) && z.seiten !== "lrou") neu.khoehe = Math.round(z.r.height);
            // Vom Rand weggezogen, macht es dort keinen Platz mehr frei.
            const f = frei, weg = oben ? z.r.y - f.y : o.ecke[0] === "l" ? z.r.x - f.x : f.x + f.width - z.r.x - z.r.width;
            if (z.seiten === "lrou" && o.ebene === "platz" && weg > 30) neu.ebene = "vorn";
            else if (oben) {
                const l = Math.round(z.r.x - f.x), re = Math.round(f.x + f.width - z.r.x - z.r.width);
                Object.assign(neu, { schirm: o.schirm, ecke: l <= re ? "lo" : "ro", dx: Math.max(8, Math.min(l, re)), dy: 8 });
            }
            Widgets.lege(karte.kennung, neu);
        }
        zug = null;
    }
    onOrtChanged: if (!zug) Widgets.merkeMass(karte.kennung, ort.width, ort.height)
}
