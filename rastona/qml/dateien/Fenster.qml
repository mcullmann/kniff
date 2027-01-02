import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic

Window {
    id: w
    property var ersteOrte: []
    property int versatz: 0
    property var mitgebracht: null          // Platz und Reiter, wenn das Fenster aus einem herausgezogenen Reiter entsteht
    property var setup: null                // Reiter und Felder, wie ein Setup sie sich gemerkt hat: {id, marke, reiter, aktuell}
    property int nr: 0                      // Nummer des Fensters auf dem Bildschirm
    property var amt: null                  // Dateien.qml; dort entstehen die Reiter
    property var reiter: []                 // jeder ein Blatt mit einem oder mehreren Feldern: Ordner (Blick) und Gäste (Terminal, Browser), bunt gemischt
    property int aktuell: 0
    readonly property var blatt: reiter[aktuell] || null
    readonly property var jetzt: blatt ? blatt.aktiv : null             // das Feld, das die Tasten hat
    readonly property var gast: jetzt && jetzt.gast ? jetzt : null
    readonly property bool geteilt: !!blatt && blatt.geteilt
    readonly property var ordner: blatt ? blatt.felder.filter(b => !b.gast) : []
    readonly property bool nackt: !!blatt && !ordner.length             // nur Gäste: Dann braucht niemand die Werkzeuge für Dateien.
    // Hat ein Gast die Tasten, gelten die Werkzeuge dem zuletzt benutzten Ordner. Gibt es keinen, steht dort ein Ersatz, den niemand sieht.
    property var letzter: null
    property var ersatz: null
    readonly property var blick: jetzt && !jetzt.gast ? jetzt : blatt && ordner.includes(blatt.letzter) ? blatt.letzter : ordner[0] || alleOrdner.find(b => b === letzter) || alleOrdner[0] || ersatz || null
    readonly property var alleOrdner: [].concat(...reiter.map(r => r.felder)).filter(b => !b.gast)
    readonly property var drueben: { const i = ordner.indexOf(blick); return ordner.length > 1 ? ordner[(i + 1) % ordner.length] : null; }
    property var geht: null                 // Dieses Fenster oder einer seiner Reiter geht zu, sobald die Gäste darin weg sind. Bleibt einer, bleibt alles.
    property var geschlossen: []
    readonly property bool gross: visibility === Window.Maximized || visibility === Window.FullScreen
    readonly property bool schmal: width < 760
    signal zu()

    title: jetzt ? jetzt.titel : "Dateien"
    flags: Qt.Window | Qt.FramelessWindowHint
    color: F.rahmen
    minimumWidth: 480
    minimumHeight: 340

    function setzeReiter(liste, vorn) {
        if (!liste.length) { reiter = []; close(); return; }
        if (!ersatz && !liste.some(r => r.felder.some(b => !b.gast)))
            ersatz = D.blick("rastona:start");
        reiter = liste;
        aktuell = Math.max(0, Math.min(liste.length - 1, vorn));
        Qt.callLater(zeigeStand);
    }
    function zeigeStand() {
        if (blatt !== gezeigt) { zuvor = gezeigt; gezeigt = blatt; }
        if (jetzt && !gast) letzter = jetzt;
        stelleGaeste();
        if (!gast) inhalt.fokus();
    }
    // Sagt gaeste.py, welche fremden Fenster wo liegen und wer die Tasten hat
    function stelleGaeste() {
        if (!nr) return;
        for (const p of inhalt.gastplaetze)
            G.stelle(nr, p.feld, p.x, p.y, p.b, p.h);
        G.zeige(nr, gast, geteilt);
    }
    function fuegeEin(neue, stelle, zeigen) {
        const l = reiter.slice(), vorn = blatt;
        for (const r of neue) r.felder.forEach(hoere);
        l.splice(stelle, 0, ...neue);
        setzeReiter(l, zeigen ? l.indexOf(zeigen) : vorn ? l.indexOf(vorn) : 0);
    }
    function hoere(b) { if (b.gast) b.weg.connect(() => gastWeg(b)); }
    function ausSetup(n) {
        const quer = k => k.teil === "rechts";
        if (n.teil) return { teil: n.teil, bei: n.bei, bund: n.teil === "unten" && quer(n.a) && quer(n.b) && Math.abs(n.a.bei - n.b.bei) < .02, a: ausSetup(n.a), b: ausSetup(n.b) };
        const g = n.art === "konsole" ? G.ausSetup(setup.id, setup.marke, n.nr) : n.art === "browser" ? G.mitSeiten(n.adressen) : null;
        return g || D.blick(n.art === "ordner" ? n.uri : "rastona:start");
    }
    function neuerReiter(uri, hinten) {
        geht = null;
        const r = amt.neuesBlatt(D.blick(uri));
        fuegeEin([r], reiter.length, hinten ? null : r);
    }
    // „Dazu“: ein Terminal im gerade gezeigten Ordner oder der Browser, gleich neben dem jetzigen Reiter
    function neuerGast(art) {
        geht = null;
        const g = gastHier(art);
        if (g) { const r = amt.neuesBlatt(g); fuegeEin([r], aktuell + 1, r); }
    }
    function gastHier(art) { const o = [blick].concat(ordner).find(b => b && b.uri.startsWith("file:")); return G.neu(art, o ? o.pfad : ""); }
    function nimmHeraus(i) {
        const neu = i < aktuell || aktuell === reiter.length - 1 ? aktuell - 1 : aktuell;
        setzeReiter(reiter.filter((_, k) => k !== i), neu);
    }
    function gastWeg(g) {
        const i = reiter.findIndex(r => r.felder.includes(g));
        if (i < 0) return;
        const r = reiter[i];
        if (r.geteilt) {
            r.nimm(g);
            if (geht === r && !r.felder.some(b => b.gast)) { schliesseReiter(i); return; }
            Qt.callLater(zeigeStand);
        }
        else if (geht === w && !reiter.some(x => x !== r && x.felder.some(b => b.gast))) { reiter = reiter.filter(x => x !== r); r.destroy(400); close(); return; }
        else { nimmHeraus(i); r.destroy(400); }
        if (geht === w && reiter.length && !reiter.some(x => x.felder.some(b => b.gast))) close();
    }
    function schliesseReiter(i) {
        const r = reiter[i], gaeste = r.felder.filter(b => b.gast);
        if (gaeste.length) {        // Sie fragen vielleicht noch nach, deshalb kommt der Reiter nach vorn. Die Ordner gehen erst, wenn alle Gäste weg sind.
            springe(i);
            geht = r;
            for (const g of gaeste) G.schliesse(g);
            return;
        }
        for (const b of r.felder.slice(1).reverse()) schliesseFeld(b);
        if (reiter.length < 2) { close(); return; }
        const b = r.felder[0];
        if (!b.start) geschlossen = geschlossen.concat([b.uri]).slice(-20);
        nimmHeraus(i);
        D.schliesse(b);
        r.destroy(400);
    }

    // ---- Felder: ein Reiter, mehrere Bereiche
    function nimmFeld(b) {
        if (!blatt || !b || b === jetzt || !blatt.felder.includes(b)) return;
        geht = null;
        blatt.aktiv = b;
        zeigeStand();
    }
    function schliesseFeld(b) {
        if (b.gast) { nimmFeld(b); G.schliesse(b); return; }
        const r = reiter.find(r => r.felder.includes(b));
        if (!r) return;
        if (!r.geteilt) { schliesseReiter(reiter.indexOf(r)); return; }
        if (!b.start) geschlossen = geschlossen.concat([b.uri]).slice(-20);
        r.nimm(b);
        zeigeStand();
        D.schliesse(b);
    }
    // Was in ein neues Feld kommt: neben einem Terminal ein zweites, sonst die Startseite. Dort ist alles einen Klick entfernt.
    function zwilling(b) {
        if (b.gast && b.art === "terminal") { const g = G.zwilling(b); hoere(g); return g; }
        return D.blick("rastona:start");
    }
    function teile(seite, neu) {
        if (!blatt) return;
        geht = null;
        const b = neu || zwilling(jetzt);
        blatt.teile(jetzt, seite, b, b);
        zeigeStand();
    }
    function danebenDazu(art) {
        const b = art === "ordner" ? D.blick(blick ? blick.uri : "rastona:start") : gastHier(art);
        if (!b) return;
        hoere(b);
        teile("rechts", b);
    }
    // Halbieren, vierteln und zurück. Es geht nichts verloren: Was keinen Platz hat, wird ein eigener Reiter und kommt beim nächsten Teilen wieder.
    function ordne(n) {
        const r = blatt;
        if (!r || n === r.felder.length) return;
        geht = null;
        const felder = r.felder, vorn = r.aktiv;
        if (n < felder.length) {
            // Unbenutzte Startseiten gehen zuerst.
            const wert = b => b === vorn ? 0 : r.leeresFeld(b) ? 2 : 1;
            const bleibt = felder.slice().sort((a, b) => wert(a) - wert(b) || felder.indexOf(a) - felder.indexOf(b)).slice(0, n);
            const weg = felder.filter(b => !bleibt.includes(b)), neue = weg.filter(b => !r.leeresFeld(b));
            r.setze(felder.filter(b => bleibt.includes(b)), vorn);
            r.gefaehrten = neue;
            r.plaetze = felder;
            for (const b of weg) if (!neue.includes(b)) D.schliesse(b);
            const l = reiter.slice();
            l.splice(aktuell + 1, 0, ...neue.map(b => amt.neuesBlatt(b)));
            setzeReiter(l, aktuell);
            return;
        }
        const allein = r.gefaehrten.map(b => reiter.find(x => x !== r && !x.geteilt && x.felder[0] === b)).filter(x => x).slice(0, n - felder.length);
        let alle = felder.concat(allein.map(x => x.felder[0]));
        if (alle.every(b => r.plaetze.includes(b)))         // jedes zurück an seinen alten Platz
            alle.sort((a, b) => r.plaetze.indexOf(a) - r.plaetze.indexOf(b));
        const neu = [];
        while (alle.length + neu.length < n) neu.push(zwilling(vorn));
        r.gefaehrten = [];
        r.setze(alle.concat(neu), n === 2 && neu.length ? neu[0] : vorn);
        const l = reiter.filter(x => !allein.includes(x));
        setzeReiter(l, l.indexOf(r));
        for (const x of allein) x.destroy(400);
    }
    function nachbar(wohin) { if (blatt) nimmFeld(blatt.nachbar(wohin)); }
    function naechstes(um) { if (geteilt) { const l = blatt.felder; nimmFeld(l[(l.indexOf(jetzt) + um + l.length) % l.length]); } }
    function alsReiter(b) {
        const r = blatt;
        if (!r || !r.geteilt) return;
        r.nimm(b);
        const l = reiter.slice(), neu = amt.neuesBlatt(b);
        l.splice(aktuell + 1, 0, neu);
        setzeReiter(l, aktuell + 1);
    }
    // Etwas anderes in dieses Feld. Ein Gast verschwindet dabei nicht, er wird ein eigener Reiter.
    function tausche(b, art) {
        nimmFeld(b);
        const neu = art === "ordner" ? D.blick(b.gast && blick ? blick.uri : "rastona:start") : gastHier(art);
        if (!neu) return;
        hoere(neu);
        blatt.tausche(b, neu);
        if (b.gast) {
            const l = reiter.slice();
            l.splice(aktuell + 1, 0, amt.neuesBlatt(b));
            setzeReiter(l, aktuell);
        } else {
            zeigeStand();
            D.schliesse(b);
        }
    }
    function feldmenue(b, x, y) {
        const andere = [["ordner", "Ordner", "ordner"], ["terminal", "Terminal", "terminal"], ["browser", "Browser", "welt"]].filter(a => a[0] !== (b.gast ? b.art : "ordner"));
        nimmFeld(b);
        menue.zeige([{ name: "Hier zeigen", titel: true }].concat(andere.map(a => ({ name: a[1], zeichen: a[2], tu: () => tausche(b, a[0]) })), [
                     { trenner: true },
                     { name: "Daneben noch eins", zeichen: "seitenblick", tu: () => teile("rechts") },
                     { name: "Darunter noch eins", zeichen: "liste", tu: () => teile("unten") },
                     { trenner: true },
                     { name: "Als eigener Reiter", zeichen: "neureiter", tu: () => alsReiter(b) },
                     { name: "Schließen", zeichen: "zu", tu: () => schliesseFeld(b) }]), x, y);
    }

    // ---- Reiter ziehen
    // Welches Feld liegt hier, und welcher Rand ist nah? In der Mitte ist keiner nah: Dort losgelassen, wird ein Reiter ein eigenes Fenster.
    function feldziel(x, y) {
        const l = inhalt.felderplaetze, von = k => Math.min(...l.map(p => p[k])), bis = (k, g) => Math.max(...l.map(p => p[k] + p[g]));
        x = Math.max(von("x"), Math.min(bis("x", "b"), x));         // Seitenleiste und Vorschau zählen als Rand.
        y = Math.max(von("y"), Math.min(bis("y", "h"), y));
        for (const p of l) {
            if (x < p.x || x > p.x + p.b || y < p.y || y > p.y + p.h) continue;
            const u = (x - p.x) / p.b, v = (y - p.y) / p.h;
            const nah = [[u, "links"], [1 - u, "rechts"], [v, "oben"], [1 - v, "unten"]].sort((a, b) => a[0] - b[0])[0];
            if (nah[0] > .32) return null;
            const s = nah[1], quer = s === "links" || s === "rechts";
            return { feld: p.feld, seite: s, x: s === "rechts" ? p.x + p.b / 2 : p.x, y: s === "unten" ? p.y + p.h / 2 : p.y, b: quer ? p.b / 2 : p.b, h: quer ? p.h : p.h / 2 };
        }
        return null;
    }
    // Wo würde der gezogene Reiter landen? Gibt das Fenster und die Stelle darin zurück und zeigt sie an.
    function zieltFeld(r) {
        const z = G.ziel(nr);
        if (z.art !== "feld") { marke.visible = false; return null; }
        const f = G.fenster(z.nr);
        if (f === w) {      // Der gezogene Reiter macht der Fläche Platz, auf der er abgelegt werden soll.
            const vorher = reiter.indexOf(vorDemZiehen);
            if (blatt === r) { if (vorher < 0 || vorDemZiehen === r) { marke.visible = false; return null; } aktuell = vorher; }
        }
        const s = f.feldziel(z.x, z.y);
        marke.visible = !!s;
        if (!s) return null;
        marke.x = f.x + s.x; marke.y = f.y + s.y; marke.width = s.b; marke.height = s.h;
        return { fenster: f, stelle: s };
    }
    property var vorDemZiehen: null         // Dieser Reiter erscheint, wenn der gezogene über die Fläche kommt.
    property var gezeigt: null
    property var zuvor: null
    function wohinter(r) {
        const i = reiter.indexOf(r);
        return blatt !== r ? blatt : zuvor !== r && reiter.includes(zuvor) ? zuvor : reiter[i - 1] || reiter[i + 1] || null;
    }
    // Alle Felder eines anderen Reiters kommen neben ein Feld von hier.
    function nimmDazu(r, s) {
        if (!blatt || r === blatt || !blatt.felder.includes(s.feld)) return;
        geht = null;
        r.felder.forEach(hoere);
        blatt.teile(s.feld, s.seite, r.baum, r.aktiv);
        zeigeStand();
        raise(); requestActivate();
    }
    // Ein Reiter wurde aus der Reihe gezogen und losgelassen: neben ein Feld, in ein anderes Fenster oder ins Freie.
    function lassLos(r) {
        const f = zieltFeld(r), z = G.ziel(nr);
        marke.visible = false;
        if (!r || !reiter.includes(r) || z.nr === nr && z.art === "dateien") return;
        const allein = reiter.length < 2, b = r.gast;
        const heraus = () => nimmHeraus(reiter.indexOf(r));         // erst aufnehmen, dann herausnehmen: Mit dem letzten Reiter schließt dieses Fenster und nähme die Gäste mit
        if (f) {
            f.fenster.nimmDazu(r, f.stelle);
            heraus();
            r.destroy(400);
        } else if (z.art === "dateien") {
            G.fenster(z.nr).nimmAuf(r);
            heraus();
        } else if (z.art === "terminal" && !(b && b.art === "terminal")) {      // Aus dem Terminalfenster wird ein gemischtes.
            if (r.felder.some(b => b.gast && !b.da)) return;
            D.neuesFensterMit(r, G.platz_von(z.nr), String(z.nr));
            heraus();
        } else if (b) {
            if (b.da) G.heraus(b, z.art === "terminal" ? z.nr : 0);
        } else if (!allein) {
            const m = G.maus();
            D.neuesFensterMit(r, [m[0] / Screen.devicePixelRatio - 60, m[1] / Screen.devicePixelRatio - 20, width, height], "");
            heraus();
        }
    }
    function nimmAuf(r) {
        fuegeEin([r], reiter.length, r);
        zeigeStand();
        raise(); requestActivate();
    }
    function alsFenster(i) {
        const r = reiter[i];
        if (r.gast) { G.heraus(r.gast, 0); return; }
        D.neuesFensterMit(r, [x + 48, y + 48, width, height], "");
        nimmHeraus(i);
    }
    function zeichenVon(b) { return !b ? "ordner" : b.gast ? (b.art === "browser" ? "welt" : "terminal") : b.start ? "heim" : b.papierkorb ? "muell" : b.etikett ? "fahne" : "ordner"; }
    function wohin() {          // Fenster, die sich als Reiter hereinholen lassen
        return G.offene().map(o => ({ name: o.titel, zeichen: o.art === "browser" ? "welt" : "terminal", tu: () => G.hole(nr, o) }));
    }
    function neumenue(x, y) {
        const offen = wohin(), t = id => inhalt.befehle_.taste(id);
        menue.zeige([{ name: "Als neuer Reiter", titel: true },
                     { name: "Ordner", zeichen: "ordner", taste: t("reiterneu"), tu: () => neuerReiter(blick ? blick.uri : "rastona:start") },
                     { name: "Terminal", zeichen: "terminal", taste: t("terminalneu"), tu: () => neuerGast("terminal") },
                     { name: "Browser", zeichen: "welt", taste: t("browserneu"), tu: () => neuerGast("browser") },
                     { trenner: true },
                     { name: "Daneben, im selben Reiter", titel: true },
                     { name: "Ordner", zeichen: "ordner", tu: () => danebenDazu("ordner") },
                     { name: "Terminal", zeichen: "terminal", tu: () => danebenDazu("terminal") },
                     { name: "Browser", zeichen: "welt", tu: () => danebenDazu("browser") }]
            .concat(offen.length ? [{ trenner: true }, { name: "Offenes Fenster hereinholen", titel: true }] : [], offen.slice(0, 8)), x, y);
    }
    function reitermenue(i, x, y) {
        const r = reiter[i], n = r.felder.length, t = id => inhalt.befehle_.taste(id), hier = tun => () => { springe(i); tun(); };
        menue.zeige([r.gast ? r.gast.da ? { name: "Als eigenes Fenster", zeichen: "fenster", tu: () => alsFenster(i) } : null : reiter.length > 1 ? { name: "Als eigenes Fenster", zeichen: "fenster", tu: () => alsFenster(i) } : null,
                     n < 2 ? { name: "Halbieren", zeichen: "seitenblick", taste: t("halbieren"), tu: hier(() => ordne(2)) } : null,
                     n < 4 ? { name: "Vierteln", zeichen: "kacheln", taste: t("vierteln"), tu: hier(() => ordne(4)) } : null,
                     n > 1 ? { name: "Wieder eins, der Rest wird zu Reitern", zeichen: "fenster", tu: hier(() => ordne(1)) } : null,
                     { trenner: true },
                     { name: "Reiter schließen", zeichen: "zu", tu: () => schliesseReiter(i) }], x, y);
    }
    function wiederReiter() {
        if (!geschlossen.length) return;
        neuerReiter(geschlossen[geschlossen.length - 1]);
        geschlossen = geschlossen.slice(0, -1);
    }
    function wechsle(um) { geht = null; aktuell = (aktuell + um + reiter.length) % reiter.length; }
    function springe(i) { geht = null; if (i < reiter.length) aktuell = i; }
    Instantiator {      // Ist ein Gast vorn, greift gaeste.py dieselben Tasten ab.
        model: 9
        Shortcut { required property int index; sequence: "Alt+" + (index + 1); onActivated: w.springe(index) }
    }
    function schiebe(um) {
        const j = Math.max(0, Math.min(reiter.length - 1, aktuell + um)), l = reiter.slice(), b = l.splice(aktuell, 1)[0];
        l.splice(j, 0, b);
        setzeReiter(l, j);
    }
    Connections {
        target: G
        function onWeiter(wirt, um) { if (wirt === w.nr) w.wechsle(um); }
        function onSpringe(wirt, i) { if (wirt === w.nr) w.springe(i); }
        function onSchiebe(wirt, um) { if (wirt === w.nr) w.schiebe(um); }
        function onDazu(wirt, wort, ort) {
            if (wirt !== w.nr) return;
            const art = wort.replace("daneben-", "");
            if (art !== wort) w.teile("rechts", art === "browser" ? w.gastHier(art) : D.blick(ort));
            else if (art === "browser") w.neuerGast(art);
            else w.neuerReiter(ort);
        }
        function onFeld(wirt, g) { if (wirt === w.nr) { w.geht = null; w.nimmFeld(g); } }
        function onBleibt(wirt) { if (wirt === w.nr) w.geht = null; }
        function onNaechstes(wirt) { if (wirt === w.nr) w.naechstes(1); }
        function onNachbar(wirt, wohin) { if (wirt === w.nr) w.nachbar(wohin); }
        function onTeile(wirt, seite) { if (wirt === w.nr) w.teile(seite); }
        function onOrdne(wirt, n) { if (wirt === w.nr) w.ordne(n); }
        function onAlsReiter(wirt, g) { if (wirt === w.nr) w.alsReiter(g); }
        function onKommt(wirt, g, wohin, zeigen) {
            if (wirt !== w.nr) return;
            const nach = w.reiter.findIndex(r => r.felder.some(b => b.gast && b.nummer === wohin)), r = w.amt.neuesBlatt(g), daneben = zeigen && w.daneben;
            w.fuegeEin([r], wohin === "vorn" ? 0 : nach < 0 ? w.reiter.length : nach + 1, zeigen ? r : null);
            if (daneben) {          // Der Ordner oder Browser, der dem Terminalfenster fehlte, kommt nicht als Reiter, sondern neben dieses Terminal.
                const d = w.daneben;
                w.daneben = null;
                w.nimmDazu(d, { feld: g, seite: "rechts" });
                w.nimmHeraus(w.reiter.indexOf(d));
                d.destroy(400);
            }
        }
    }
    property var daneben: null              // Reiter, der gleich neben ein Terminal rückt
    readonly property int rand: gross ? 0 : 5
    function oeffneEintrag(e, neu) {
        if (e.uri.startsWith("laufwerk:") || e.uri.startsWith("geheim:"))
            D.bindeEin(e.uri, blick);
        else if (neu)
            neuerReiter(e.uri, true);
        else
            blick.gehe(e.uri);
    }
    HoverHandler {
        property var ort: null
        enabled: !F.gezeigt
        onPointChanged: { const p = point.scenePosition; if (ort && (Math.abs(p.x - ort.x) > 2 || Math.abs(p.y - ort.y) > 2)) F.gezeigt = true; ort = ort || Qt.point(p.x, p.y); }
    }
    Component.onCompleted: {
        // Einmal setzen, nicht binden: Sonst zöge jede Größenänderung das Fenster wieder in die Mitte.
        const alt = mitgebracht || setup || versatz ? null : JSON.parse(D.letzterPlatz());        // gleich dort, wo es zuletzt zuging
        const p = mitgebracht ? mitgebracht.platz : alt || [];
        width = Math.min(p[2] || D.werte.fenster[0], Screen.width - 20);
        height = Math.min(p[3] || D.werte.fenster[1], Screen.height - 20);
        x = p.length ? p[0] : Screen.virtualX + Math.max(0, (Screen.width - width) / 2) + versatz * 28;
        y = p.length ? Math.max(Screen.virtualY, p[1]) : Screen.virtualY + Math.max(0, (Screen.height - height) / 2 - 20) + versatz * 28;
        nr = G.melde_an(w);
        if ((!p.length || alt) && !setup)
            G.ohneOrt(nr);
        if (setup) {
            G.kennzeichne(nr, setup.marke);
            const neue = setup.reiter.map(b => amt.blattplan.createObject(amt, { baum: ausSetup(b) }));
            for (const r of neue) r.aktiv = r.felder[0];
            fuegeEin(neue, 0, neue[setup.aktuell] || neue[0]);
            zeigeStand();
        }
        for (const o of ersteOrte)
            neuerReiter(o, reiter.length > 0);
        if (mitgebracht && mitgebracht.reiter.length) {
            fuegeEin(mitgebracht.reiter, 0, mitgebracht.reiter[0]);
            zeigeStand();
        }
        if (mitgebracht && mitgebracht.dazu)
            neuerGast(mitgebracht.dazu);
        if (mitgebracht && mitgebracht.daneben)
            daneben = reiter[0] || null;
        if (mitgebracht && mitgebracht.terminal)
            G.hole(nr, { art: "terminal", nr: mitgebracht.terminal, wohin: daneben ? "neben" : "vorn" });
    }
    onClosing: e => {
        const felder = [].concat(...reiter.map(r => r.felder)), gaeste = felder.filter(b => b.gast);
        if (gaeste.length) {            // erst dürfen alle Gäste gehen, das letzte „weg“ schließt dann das Fenster
            e.accepted = false;
            geht = w;
            for (const g of gaeste) G.schliesse(g);
            return;
        }
        D.verklinge(w);
        if (!gross && height < Screen.desktopAvailableHeight - 90)      // eine angedockte Hälfte ist keine Wunschgröße
            D.setze("fenster", [width, height]);
        if (reiter.length)
            D.merkeReiter(felder.filter(b => !b.gast).map(b => b.uri));
        for (const b of felder.concat(ersatz ? [ersatz] : []))
            D.schliesse(b);
        for (const r of reiter) r.destroy(400);
        G.melde_ab(nr);
        zu();
    }
    onAktuellChanged: Qt.callLater(zeigeStand)
    onBlattChanged: Qt.callLater(zeigeStand)
    onActiveChanged: if (active && !gast && !(activeFocusItem && activeFocusItem.activeFocus && activeFocusItem !== contentItem)) inhalt.fokus()

    // Der Hintergrund: das Bild des Schreibtischs, stark getönt
    Image {
        anchors.fill: parent
        source: F.d.grund ? "image://datei/grund/" + F.d.grund : ""
        fillMode: Image.PreserveAspectCrop
        smooth: true
    }
    Rectangle { anchors.fill: parent; color: F.rahmen; opacity: F.d.grund && !F.flach ? 1 - D.werte.grundstaerke / 100 : 1 }
    Rectangle {
        visible: !F.flach
        width: parent.width; height: 190
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.alpha(F.akzent, F.dunkel ? .16 : .12) }
            GradientStop { position: 1; color: Qt.alpha(F.akzent, 0) }
        }
    }

    // ---- Titelzeile mit Reitern
    Item {
        id: kopf
        width: parent.width; height: 46
        // Ein Reiter aus einem Terminalfenster: GTK bietet ihn unter eigenen Namen an, geholt wird er über D-Bus.
        function reiterkommt(d) { return d.formats.includes("GTK_NOTEBOOK_TAB"); }
        function nimmReiter(d) { d.accept(Qt.MoveAction); G.hole_gezogenen(w.nr); }
        DropArea {
            anchors.fill: parent
            onEntered: d => { d.accepted = kopf.reiterkommt(d); }
            onDropped: d => { if (kopf.reiterkommt(d)) kopf.nimmReiter(d); }
        }
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton
            property point ab
            onPressed: m => ab = Qt.point(m.x, m.y)
            onPositionChanged: m => { if (pressed && Math.abs(m.x - ab.x) + Math.abs(m.y - ab.y) > 6) w.startSystemMove(); }
            onDoubleClicked: w.gross ? w.showNormal() : w.showMaximized()
        }
        Row {
            id: reiterreihe
            x: F.d.links ? rahmenknoepfe.width + 22 : 10; y: 7; spacing: 4
            readonly property real breite: Math.min(214, (kopf.width - 238 - teiler.width) / Math.max(1, w.reiter.length) - 4)
            Repeater {
                model: w.reiter.length      // nicht die Liste selbst: Sonst entstünden beim Verschieben alle Schilder neu, und die Maus verlöre den Reiter
                Rectangle {
                    id: r
                    required property int index
                    readonly property var modelData: w.reiter[index] || null
                    readonly property bool an: index === w.aktuell
                    width: reiterreihe.breite; height: 34
                    radius: F.klein + 1
                    color: an ? F.karte : "transparent"      // sofort: Beim Einblenden schiene der Schatten dunkel durch
                    border.width: an ? 1 : 0; border.color: Qt.alpha(F.linie, .9)
                    Rectangle { visible: !r.an; anchors.fill: parent; radius: parent.radius; color: Qt.alpha(F.text, rm.containsMouse || ziel.containsDrag ? .1 : .035); Behavior on color { ColorAnimation { duration: F.dauer / 2; easing.type: Easing.InOutQuad } } }
                    Schatten { visible: r.an; ecke: r.radius; staerke: .6; tief: 1 }
                    Rectangle { visible: r.an; width: 26; height: 3; radius: 1.5; color: F.akzent; anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter } }
                    Z { id: rz; x: 11; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; zeichen: w.zeichenVon(r.modelData ? r.modelData.aktiv : null); farbe: r.an ? F.akzent : F.neben }
                    T { anchors { left: rz.right; leftMargin: 8; right: rx.left; verticalCenter: parent.verticalCenter } text: r.modelData ? r.modelData.titel : ""; color: r.an ? F.text : F.neben; font.weight: r.an ? Font.DemiBold : Font.Normal }
                    MouseArea {
                        id: rm
                        anchors.fill: parent; hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
                        property bool draussen: false       // aus der Reihe gezogen
                        property var gezogen: null
                        onPressed: m => { if (m.button === Qt.LeftButton) { w.vorDemZiehen = w.wohinter(r.modelData); gezogen = r.modelData; w.springe(r.index); } }
                        onClicked: m => {
                            if (m.button === Qt.MiddleButton) w.schliesseReiter(r.index);
                            else if (m.button === Qt.RightButton) { const p = mapToGlobal(m.x, m.y); w.reitermenue(r.index, p.x, p.y); }
                        }
                        onReleased: if (draussen) { draussen = false; fahne.visible = false; w.lassLos(gezogen); }
                        onCanceled: { draussen = false; fahne.visible = false; marke.visible = false; }
                        onPositionChanged: m => {
                            if (!(pressedButtons & Qt.LeftButton)) return;
                            const imKopf = mapToItem(kopf, m.x, m.y), p = mapToGlobal(m.x, m.y);
                            draussen = imKopf.y < -24 || imKopf.y > kopf.height + 24 || imKopf.x < -24 || imKopf.x > kopf.width + 24;
                            fahne.text = gezogen.titel;
                            fahne.x = p.x + 14; fahne.y = p.y + 14;
                            fahne.visible = draussen;
                            if (draussen) { w.zieltFeld(gezogen); return; }
                            marke.visible = false;
                            if (w.blatt !== gezogen) w.springe(w.reiter.indexOf(gezogen));
                            const j = Math.max(0, Math.min(w.reiter.length - 1, Math.floor(mapToItem(reiterreihe, m.x, 0).x / (reiterreihe.breite + 4))));
                            if (j !== w.aktuell) {
                                w.schiebe(j - w.aktuell);
                            }
                        }
                    }
                    Rectangle {
                        id: rx
                        visible: rm.containsMouse || xm.containsMouse || r.an
                        anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                        width: 22; height: 22; radius: F.klein - 1
                        color: Qt.alpha(F.text, xm.containsMouse ? .14 : 0)
                        Z { anchors.centerIn: parent; width: 13; height: 13; zeichen: "zu"; strich: 2; farbe: F.neben }
                        MouseArea { id: xm; anchors.fill: parent; hoverEnabled: true; onClicked: w.schliesseReiter(r.index) }
                    }
                    DropArea {
                        id: ziel
                        anchors.fill: parent
                        onEntered: d => { if (kopf.reiterkommt(d)) d.accept(Qt.MoveAction); else aufspringen.restart(); }
                        onExited: aufspringen.stop()
                        onDropped: d => {
                            aufspringen.stop();
                            if (kopf.reiterkommt(d)) { kopf.nimmReiter(d); return; }
                            const b = r.modelData.aktiv;
                            if (b.gast) G.dateien(b, d.urls); else D.abgelegt(d.urls, b.uri, Qt.NoModifier);
                            d.accept(Qt.CopyAction);
                        }
                        Timer { id: aufspringen; interval: 600; onTriggered: w.aktuell = r.index }
                    }
                }
            }
            Taster { anchors.verticalCenter: parent.verticalCenter; hoehe: 30; zeichen: "neureiter"; hilfe: "Neuer Reiter (Strg+T)"; onClicked: w.neuerReiter("rastona:start") }
            Taster { id: dazu; anchors.verticalCenter: parent.verticalCenter; hoehe: 30; implicitWidth: 24; zeichen: "runter"; hilfe: "Ordner, Terminal oder Browser dazu"; onClicked: { const p = mapToGlobal(0, height + 5); w.neumenue(p.x, p.y); } }
        }
        Row {       // Halbieren und vierteln, dieselben Knöpfe wie im Terminal: nur, was gerade etwas tut
            id: teiler
            spacing: 1
            x: (F.d.links ? kopf.width - 8 : rahmenknoepfe.x - 10) - width
            anchors.verticalCenter: parent.verticalCenter
            readonly property int n: w.blatt ? w.blatt.felder.length : 1
            Repeater {
                model: [[1, "Nur eins, der Rest wird zu Reitern", "eins"], [2, "Halbieren", "halbieren"], [4, "Vierteln", "vierteln"]]
                Taster {
                    id: tk
                    required property var modelData
                    readonly property int ziel: modelData[0]
                    hoehe: 30; hilfe: modelData[1] + " (" + inhalt.befehle_.taste(modelData[2]) + ")"
                    visible: ziel === 1 ? teiler.n > 1 : ziel !== teiler.n && teiler.n <= 4
                    onClicked: w.ordne(ziel)
                    Grid {
                        anchors.centerIn: parent
                        columns: tk.ziel > 1 ? 2 : 1; spacing: -1
                        Repeater { model: tk.ziel; Rectangle { width: tk.ziel > 1 ? 9 : 17; height: tk.ziel > 2 ? 7 : 13; color: "transparent"; border.color: F.text } }
                    }
                }
            }
        }
        Row {
            id: rahmenknoepfe
            HoverHandler { id: knopfmaus }
            readonly property bool ampel: F.d.ampel.length > 0
            x: F.d.links ? (ampel ? 12 : 6) : parent.width - width - (ampel ? 12 : 6)
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2
            Repeater {
                // rechts wie bei Windows, links wie beim Mac: Schließen liegt immer außen
                model: F.d.links ? [2, 0, 1] : [0, 1, 2]
                Rectangle {
                    required property int modelData
                    readonly property int index: modelData
                    readonly property var art: [["klein", "Verkleinern"], [w.gross ? "normal" : "gross", w.gross ? "Wieder kleiner" : "Vergrößern"], ["zu", "Schließen"]][index]
                    readonly property bool ampel: rahmenknoepfe.ampel
                    width: ampel ? 22 : 42; height: ampel ? 26 : 32; radius: F.klein
                    color: ampel || !km.containsMouse ? "transparent" : index === 2 ? "#c42b1c" : Qt.alpha(F.text, .1)
                    Accessible.role: Accessible.Button
                    Accessible.name: art[1]
                    Rectangle {
                        visible: parent.ampel
                        anchors.centerIn: parent
                        width: 14; height: 14; radius: 7
                        readonly property color ton: parent.ampel ? F.d.ampel[[1, 2, 0][parent.index]] : "transparent"
                        color: w.active || knopfmaus.hovered ? (km.pressed ? Qt.darker(ton, 1.2) : ton) : Qt.alpha(F.text, .2)
                        border.width: 1; border.color: Qt.rgba(0, 0, 0, .12)
                    }
                    Z {
                        visible: !parent.ampel || knopfmaus.hovered
                        anchors.centerIn: parent
                        width: parent.ampel ? 11 : 16; height: width; strich: parent.ampel ? 3 : 1.7
                        zeichen: parent.art[0]
                        farbe: parent.ampel ? "#1c1c1e" : parent.index === 2 && km.containsMouse ? "white" : F.text
                    }
                    MouseArea { id: km; anchors.fill: parent; hoverEnabled: true; onClicked: index === 0 ? w.showMinimized() : index === 2 ? w.close() : w.gross ? w.showNormal() : w.showMaximized() }
                }
            }
        }
    }

    Inhalt {
        id: inhalt
        fenster: w
        blick: w.blick
        anchors { top: kopf.bottom; left: parent.left; right: parent.right; bottom: parent.bottom }
        onGastplaetzeChanged: Qt.callLater(w.stelleGaeste)
        onLoecherChanged: if (w.nr) G.stanze(w.nr, JSON.stringify(loecher))
    }
    Reitermenue { id: menue; onZu: if (!w.gast) inhalt.fokus() }
    Window {        // zeigt beim Ziehen, wohin der Reiter käme; ein eigenes Fenster, damit es auch über Gästen liegt
        id: marke
        flags: Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowTransparentForInput
        color: Qt.alpha(F.akzent, .35)
        Rectangle { anchors.fill: parent; color: "transparent"; border { width: 2; color: F.akzent } }
    }
    Window {        // der gezogene Reiter an der Maus
        id: fahne
        property alias text: fahnenwort.text
        flags: Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowTransparentForInput
        width: Math.min(230, fahnenwort.implicitWidth + 36); height: 34
        color: F.karte
        Rectangle { anchors.fill: parent; color: "transparent"; border.color: F.akzent }
        T { id: fahnenwort; anchors { fill: parent; leftMargin: 12; rightMargin: 12 } verticalAlignment: Text.AlignVCenter; font.weight: Font.DemiBold }
    }

    // ---- Rand: Lichtkante und Griffe zum Ziehen
    Rectangle {
        visible: !w.gross
        anchors.fill: parent
        color: "transparent"; radius: F.d.fensterecke; border.color: F.d.kante
    }
    Rectangle {
        visible: !w.gross && F.d.licht !== ""
        x: F.d.fensterecke; width: parent.width - 2 * x; height: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.alpha(F.d.licht || "white", 0) }
            GradientStop { position: .3; color: Qt.alpha(F.d.licht || "white", F.d.lichtdeckung) }
            GradientStop { position: 1; color: Qt.alpha(F.d.licht || "white", 0) }
        }
    }
    Repeater {
        model: w.gross ? [] : [Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge, Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge, Qt.RightEdge | Qt.BottomEdge]
        MouseArea {
            required property int modelData
            readonly property bool l: modelData & Qt.LeftEdge
            readonly property bool re: modelData & Qt.RightEdge
            readonly property bool o: modelData & Qt.TopEdge
            readonly property bool u: modelData & Qt.BottomEdge
            readonly property bool eck: (l || re) && (o || u)
            width: eck ? 12 : l || re ? 5 : w.width - 24
            height: eck ? 12 : o || u ? 5 : w.height - 24
            x: l ? 0 : re ? w.width - width : 12
            y: o ? 0 : u ? w.height - height : 12
            cursorShape: eck ? (l === o ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor) : l || re ? Qt.SizeHorCursor : Qt.SizeVerCursor
            onPressed: w.startSystemResize(modelData)
        }
    }
}
