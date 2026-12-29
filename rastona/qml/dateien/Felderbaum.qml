import QtQuick

// Ein Reiter: ein Feld oder mehrere nebeneinander, wie im Terminal. Ein Feld ist ein Ordner (Blick) oder ein Gast (Terminal, Browser).
// Die Aufteilung ist ein Baum. Sein Knoten: {teil: "rechts" oder "unten", a, b, bei: Anteil von a, bund: beide Reihen teilen sich die senkrechte Fuge}
QtObject {
    id: t
    property var baum: null
    property var aktiv: null
    property var letzter: null              // der zuletzt benutzte Ordner; ihm gelten die Werkzeuge, solange ein Gast die Tasten hat
    property var gefaehrten: []             // Felder, die beim Zusammenlegen eigene Reiter wurden: Sie kommen beim nächsten Teilen wieder.
    property var plaetze: []
    readonly property int fuge: 8
    readonly property var felder: lauf(baum)
    readonly property bool geteilt: felder.length > 1
    readonly property var gast: !geteilt && aktiv && aktiv.gast ? aktiv : null          // der ganze Reiter ist ein Gast
    readonly property bool leer: !felder.some(b => !leeresFeld(b))
    readonly property string titel: aktiv ? aktiv.titel + (geteilt ? "  +" + (felder.length - 1) : "") : ""
    onAktivChanged: if (aktiv && !aktiv.gast) letzter = aktiv

    function leeresFeld(b) { return !b.gast && b.start; }
    function lauf(n) { return !n ? [] : n.teil ? lauf(n.a).concat(lauf(n.b)) : [n]; }
    function paar(wie, a, b) { return { teil: wie, a: a, b: b, bei: .5, bund: false }; }
    function mit(n, werte) { return Object.assign({}, n, werte); }
    function ersetze(n, alt, neu) { return n === alt ? neu : n.teil ? mit(n, { a: ersetze(n.a, alt, neu), b: ersetze(n.b, alt, neu) }) : n; }
    function ohne(n, feld) {
        if (n === feld) return null;
        if (!n.teil) return n;
        const a = ohne(n.a, feld), b = ohne(n.b, feld);
        return !a ? b : !b ? a : mit(n, { a: a, b: b, bund: n.bund && !!a.teil && !!b.teil });
    }

    // Bis zu vier Felder neu anordnen: eins, zwei nebeneinander, drei oder vier im Quadrat
    function setze(liste, vorn) {
        const l = liste;
        baum = l.length < 2 ? l[0] : l.length === 2 ? paar("rechts", l[0], l[1]) : l.length === 3 ? paar("rechts", l[0], paar("unten", l[1], l[2]))
             : mit(paar("unten", paar("rechts", l[0], l[1]), paar("rechts", l[2], l[3])), { bund: true });
        aktiv = l.includes(vorn) ? vorn : l[0];
    }
    // Neben ein Feld kommt ein neues; „neu“ darf auch der ganze Baum eines anderen Reiters sein.
    function teile(feld, seite, neu, vorn) {
        const davor = seite === "links" || seite === "oben";
        baum = ersetze(baum, feld, paar(seite === "links" || seite === "rechts" ? "rechts" : "unten", davor ? neu : feld, davor ? feld : neu));
        aktiv = vorn;
    }
    function tausche(feld, neu) {
        const vorn = aktiv === feld;
        baum = ersetze(baum, feld, neu);
        if (vorn) aktiv = neu;
    }
    function nimm(feld) {
        const i = felder.indexOf(feld);
        baum = ohne(baum, feld);
        if (letzter === feld) letzter = null;
        if (aktiv === feld) aktiv = felder[Math.min(i, felder.length - 1)] || null;
    }

    // ---- Platz
    // {felder: [{feld, x, y, b, h}], fugen: [{weg, paar, x, y, b, h, von, lang}]}; „weg“ führt im Baum zum Knoten der Fuge.
    function lege(x, y, b, h) {
        const aus = { felder: [], fugen: [] };
        function ordne(n, x, y, b, h, weg) {
            if (!n) return;
            if (!n.teil) { aus.felder.push({ feld: n, x: x, y: y, b: b, h: h }); return; }
            const quer = n.teil === "rechts", lang = (quer ? b : h) - fuge, eins = Math.round(lang * n.bei);
            aus.fugen.push({ weg: weg, paar: n.teil, x: quer ? x + eins : x, y: quer ? y : y + eins, b: quer ? fuge : b, h: quer ? h : fuge, von: quer ? x : y, lang: lang });
            if (quer) { ordne(n.a, x, y, eins, h, weg + "a"); ordne(n.b, x + eins + fuge, y, lang - eins, h, weg + "b"); }
            else { ordne(n.a, x, y, b, eins, weg + "a"); ordne(n.b, x, y + eins + fuge, b, lang - eins, weg + "b"); }
        }
        ordne(baum, x, y, b, h, "");
        return aus;
    }
    function schiebe(weg, anteil) {
        const t = Math.max(.12, Math.min(.88, anteil));
        function lauf(n, weg) {
            if (!weg) return mit(n, { bei: t });
            return weg[0] === "a" ? mit(n, { a: lauf(n.a, weg.slice(1)) }) : mit(n, { b: lauf(n.b, weg.slice(1)) });
        }
        let neu = lauf(baum, weg);
        if (baum.bund && weg.length === 1)      // Die senkrechte Fuge läuft durch: Zieht man oben, geht sie unten mit.
            neu = lauf(neu, weg === "a" ? "b" : "a");
        baum = neu;
    }
    // Das Feld in dieser Richtung, das am nächsten liegt
    function nachbar(wohin) {
        const l = lege(0, 0, 1000, 1000).felder, mitte = p => [p.x + p.b / 2, p.y + p.h / 2], von = mitte(l.find(p => p.feld === aktiv));
        let nah = null, weit = Infinity;
        for (const p of l) {
            const m = mitte(p), dx = m[0] - von[0], dy = m[1] - von[1];
            const vor = { links: -dx, rechts: dx, oben: -dy, unten: dy }[wohin], quer = wohin === "links" || wohin === "rechts" ? dy : dx;
            if (p.feld !== aktiv && vor > 20 && Math.abs(quer) * 2 + vor < weit) { nah = p.feld; weit = Math.abs(quer) * 2 + vor; }
        }
        return nah;
    }
}
