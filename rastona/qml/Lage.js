.pragma library

// Wo Widgets außerhalb der Fläche hinter der Uhr liegen. Alles in Bildschirmpunkten über alle Bildschirme hinweg.
// schirme: K.lage.tisch, je Bildschirm echtx, echty, width, height und frei (das, was keine Leiste belegt).

const RAND = 14;        // so weit bleibt ein eingerastetes Widget vom Rand weg
const NAH = 12;         // näher als das rastet es ein

function klemme(w, von, bis) { return Math.max(von, Math.min(w, Math.max(von, bis))); }

function schirmVon(x, y, schirme, haupt) {
    return schirme.find(s => x >= s.echtx && x < s.echtx + s.width && y >= s.echty && y < s.echty + s.height) || schirme[haupt] || schirme[0];
}

// Die Bildschirme ohne die Streifen, die angedockte Widgets am linken, rechten oder oberen Rand belegen
function neben(schirme, raender) {
    return schirme.map(s => {
        const f = s.frei, hier = seite => Math.max(0, ...raender.filter(r => r.seite === seite && r.x === s.echtx && r.y === s.echty).map(r => r.dicke));
        const l = Math.max(f.x, s.echtx + hier("links")), re = Math.min(f.x + f.width, s.echtx + s.width - hier("rechts"));
        const o = Math.max(f.y, s.echty + hier("oben"));
        return Object.assign({}, s, { frei: Qt.rect(l, o, Math.max(re - l, 1), Math.max(f.y + f.height - o, 1)) });
    });
}

// Der gemerkte Platz als Rechteck. Es liegt immer ganz auf dem Bildschirm, auch wenn dieser kleiner geworden ist.
function platz(o, b, h, schirme, haupt) {
    const f = (schirme.find(s => s.name === o.schirm) || schirme[haupt] || schirme[0]).frei, ecke = o.ecke || "ro";
    return Qt.rect(klemme(ecke[0] === "l" ? f.x + o.dx : f.x + f.width - b - o.dx, f.x, f.x + f.width - b),
                   klemme(ecke[1] === "o" ? f.y + o.dy : f.y + f.height - h - o.dy, f.y, f.y + f.height - h), b, h);
}

// Umgekehrt: Aus einem Rechteck werden die nächste Ecke und der Abstand zu ihr.
function ecke(r, schirme, haupt) {
    const s = schirmVon(r.x + r.width / 2, r.y + r.height / 2, schirme, haupt), f = s.frei;
    const l = r.x - f.x, re = f.x + f.width - r.x - r.width, o = r.y - f.y, u = f.y + f.height - r.y - r.height;
    return { schirm: s.name, ecke: (l <= re ? "l" : "r") + (o <= u ? "o" : "u"), dx: Math.max(0, Math.round(Math.min(l, re))), dy: Math.max(0, Math.round(Math.min(o, u))) };
}

// Rückt eine Kante an die nächste Linie; null, wenn keine nah genug ist.
function naechste(kante, linien) {
    let beste = null;
    for (const l of linien) if (Math.abs(l - kante) <= NAH && (beste === null || Math.abs(l - kante) < Math.abs(beste - kante))) beste = l;
    return beste;
}

// An welchem Rand es beim Loslassen andockt: Die Maus ist ganz außen, oder das Widget (r, darf fehlen) berührt den Rand oder die Leiste dort.
// Liegt dahinter ein weiterer Bildschirm, muss die Kante genau am Rand liegen, sonst käme man nicht hinüber.
function randVon(r, maus, s, schirme) {
    const re = s.echtx + s.width, f = s.frei;
    if (maus.x <= s.echtx + 2) return "links";
    if (maus.x >= re - 3) return "rechts";
    if (maus.y <= s.echty + 2) return "oben";
    if (!r) return "";
    const seitlich = x => schirme.some(a => (a.echtx + a.width === x || a.echtx === x) && (a.echtx !== s.echtx || a.echty !== s.echty) && a.echty < s.echty + s.height && s.echty < a.echty + a.height);
    const darueber = schirme.some(a => a.echty + a.height === s.echty && a.echtx < re && s.echtx < a.echtx + a.width);
    const beruehrt = (abstand, innen) => innen ? Math.abs(abstand) <= 7 : abstand <= 4;
    if (beruehrt(r.x - f.x, seitlich(s.echtx))) return "links";
    if (beruehrt(f.x + f.width - r.x - r.width, seitlich(re))) return "rechts";
    return beruehrt(r.y - f.y, darueber) ? "oben" : "";
}

// Linien, an denen Kanten einrasten: der Rand des Bildschirms und die Kanten der anderen Widgets, bündig oder mit Abstand daneben.
function linien(andere, f, abstand) {
    const x = { a: [f.x, f.x + RAND], e: [f.x + f.width, f.x + f.width - RAND] }, y = { a: [f.y, f.y + RAND], e: [f.y + f.height, f.y + f.height - RAND] };
    for (const r of andere) {
        x.a.push(r.x, r.x + r.width + abstand); x.e.push(r.x + r.width, r.x - abstand);
        y.a.push(r.y, r.y + r.height + abstand); y.e.push(r.y + r.height, r.y - abstand);
    }
    return { x: x, y: y };
}

// seiten: welche Kanten sich bewegen. Beim Verschieben alle ("lrou"), beim Ziehen an der Größe nur die angefassten.
function raste(r, seiten, l) {
    let x = r.x, y = r.y, re = r.x + r.width, u = r.y + r.height;
    const alle = seiten === "lrou";
    const li = seiten.includes("l") ? naechste(x, l.x.a) : null, rl = seiten.includes("r") ? naechste(re, l.x.e) : null;
    const ol = seiten.includes("o") ? naechste(y, l.y.a) : null, ul = seiten.includes("u") ? naechste(u, l.y.e) : null;
    if (alle) {
        if (li !== null) { re += li - x; x = li; } else if (rl !== null) { x += rl - re; re = rl; }
        if (ol !== null) { u += ol - y; y = ol; } else if (ul !== null) { y += ul - u; u = ul; }
    } else {
        if (li !== null) x = li;
        if (rl !== null) re = rl;
        if (ol !== null) y = ol;
        if (ul !== null) u = ul;
    }
    return Qt.rect(x, y, re - x, u - y);
}

// Zieht an Kanten, ohne das Widget kleiner als erlaubt zu machen.
function zieh(r, seiten, dx, dy, kb, kh) {
    let x = r.x, y = r.y, re = r.x + r.width, u = r.y + r.height;
    if (seiten.includes("l")) x = Math.min(x + dx, re - kb);
    if (seiten.includes("r")) re = Math.max(re + dx, x + kb);
    if (seiten.includes("o")) y = Math.min(y + dy, u - kh);
    if (seiten.includes("u")) u = Math.max(u + dy, y + kh);
    return Qt.rect(x, y, re - x, u - y);
}

// Angedockte Widgets, die sich im Weg stehen, rücken untereinander. Reicht die Höhe nicht für alle, geben die höchsten ab; sie lassen sich dann rollen.
// alle: je { id, r (gewünschtes Rechteck), wo (gemerkte Höhe, bestimmt die Reihenfolge), f (freie Fläche des Bildschirms) }; Antwort: id -> { y, h }
function stapel(alle, abstand) {
    const aus = {}, offen = alle.slice().sort((a, b) => a.r.y - b.r.y || a.r.x - b.r.x);
    while (offen.length) {
        const g = [offen.shift()];      // alle, die sich waagerecht überdecken, bilden einen Stapel
        for (let i = 0; i < offen.length; i++)
            if (g.some(a => a.f.x === offen[i].f.x && a.f.y === offen[i].f.y && a.r.x < offen[i].r.x + offen[i].r.width && offen[i].r.x < a.r.x + a.r.width)) { g.push(offen.splice(i, 1)[0]); i = -1; }
        const rand = g.length > 1 ? abstand : 0;
        g.sort((a, b) => a.wo - b.wo);
        const f = g[0].f, platz = f.height - 2 * abstand - (g.length - 1) * abstand, hoch = g.map(a => a.r.height);
        const summe = grenze => hoch.reduce((s, h) => s + Math.min(h, grenze), 0);
        let grenze = Math.max(...hoch);
        if (g.length > 1 && summe(grenze) > platz) {
            let von = 60, bis = grenze;
            while (bis - von > 1) { const m = (von + bis) / 2; if (summe(m) > platz) bis = m; else von = m; }
            grenze = Math.floor(von);
        }
        const h = hoch.map(x => Math.min(x, grenze)), y = g.map(a => Math.max(f.y + rand, a.r.y));
        for (let i = 1; i < g.length; i++) y[i] = Math.max(y[i], y[i - 1] + h[i - 1] + abstand);
        for (let i = g.length - 1, unten = f.y + f.height; i >= 0; i--) { y[i] = Math.max(f.y, Math.min(y[i], unten - h[i] - rand)); unten = y[i]; }
        g.forEach((a, i) => aus[a.id] = { y: y[i], h: h[i] });
    }
    return aus;
}

// Dasselbe für den oberen Rand: nebeneinander statt untereinander. Antwort: id -> { x, b }
function reihe(alle, abstand) {
    const kipp = r => Qt.rect(r.y, r.x, r.height, r.width), aus = stapel(alle.map(a => Object.assign({}, a, { r: kipp(a.r), f: kipp(a.f) })), abstand);
    for (const k in aus) aus[k] = { x: aus[k].y, b: aus[k].h };
    return aus;
}

function schneidet(a, b) { return a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height; }

// Plätze für Widgets, die noch niemand verschoben hat: von rechts oben spaltenweise nach links, an den übrigen vorbei.
// wartend: je [Kennung, Breite, Höhe]; belegt: Rechtecke
function vonAllein(wartend, belegt, f, abstand) {
    const aus = {}, da = belegt.slice();
    for (const w of wartend) {
        const b = w[1], h = w[2];
        let platz = null;
        for (let x = f.x + f.width - RAND - b; !platz && x >= f.x; ) {
            let y = f.y + RAND, stoert = null, weiter = x - 1;
            while (y + h <= f.y + f.height || y === f.y + RAND) {
                const hier = Qt.rect(x, y, b, h);
                stoert = da.find(r => schneidet(r, hier)) || null;
                if (!stoert) { platz = hier; break; }
                y = stoert.y + stoert.height + abstand;
            }
            // Nächste Spalte: links neben allem, was in dieser Breite steht
            for (const r of da) if (r.x < x + b && r.x + r.width > x) weiter = Math.min(weiter, r.x - abstand - b);
            x = weiter;
        }
        aus[w[0]] = platz || Qt.rect(f.x + f.width - RAND - b, f.y + RAND, b, h);
        da.push(aus[w[0]]);
    }
    return aus;
}
