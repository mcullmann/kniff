import QtQuick
import "Lage.js" as Lage

// Widgets, die auf dem Schreibtisch liegen, hinter den Fenstern. Wer sie noch nicht verschoben hat, findet sie von rechts oben an aufgereiht.
Item {
    id: feld
    // Der Schreibtisch ist ein einziges Fenster über alle Bildschirme und zählt ab der linken oberen Ecke.
    readonly property real linksoben: Math.min(...K.lage.tisch.map(s => s.echtx - s.x))
    // Neben dem, was am Rand angedockt ist, nicht darunter
    readonly property var schirme: Lage.neben(K.lage.tisch, Widgets.raender)
    readonly property var schirm: schirme[K.lage.schirmnr] || schirme[0]
    function versatz(r) { const s = Lage.schirmVon(r.x + r.width / 2, r.y + r.height / 2, K.lage.tisch, K.lage.schirmnr); return Qt.point(s.x - s.echtx, s.y - s.echty); }
    function karte(kennung) { for (let i = 0; i < karten.count; i++) if (karten.itemAt(i) && karten.itemAt(i).kennung === kennung) return karten.itemAt(i); return null; }
    readonly property var plaetze: {
        const wartend = [], belegt = [];
        for (let i = 0; i < karten.count; i++) {
            const k = karten.itemAt(i);
            if (!k) continue;
            if (k.o.ecke === "" && !k.platz.zug) wartend.push([k.kennung, k.platz.breite, k.platz.hoehe]);
            else if (!k.platz.zug) belegt.push(k.platz.ort);
        }
        return Lage.vonAllein(wartend, belegt, schirm.frei, Widgets.allgemein.abstand);
    }
    visible: karten.count > 0
    Zeitlauf { id: lauf }
    Repeater {
        id: karten
        model: Widgets.aufSchreibtisch
        WidgetKarte {
            id: karte
            readonly property alias platz: lage
            readonly property point v: feld.versatz(lage.ort)
            x: lage.ort.x + v.x
            y: lage.ort.y + v.y
            width: lage.ort.width
            platzziel: lage.ort
            festhoehe: lage.zug ? lage.ort.height : lage.festhoehe
            zeit: lauf
            spalte: 0
            schreibtisch: true
            halter: lage
            WidgetPlatz {
                id: lage
                karte: karte.selbst
                schirme: feld.schirme
                gemerkt: feld.plaetze[karte.kennung] || null
                andere: () => { const aus = []; for (let i = 0; i < karten.count; i++) { const k = karten.itemAt(i); if (k && k !== karte) aus.push(k.platz.ort); } return aus; }
            }
        }
    }
}
