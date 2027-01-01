.pragma library

const tage = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"];

// Die gedrückte Ziffer 0 bis 9, sonst -1. Wo die Ziffern nur mit Umschalt kommen, etwa auf der französischen Tastatur, zählt der Platz der Taste.
function ziffer(e) {
    if (e.key >= 0x30 && e.key <= 0x39) return e.key - 0x30;
    return e.nativeScanCode >= 10 && e.nativeScanCode <= 19 ? (e.nativeScanCode - 9) % 10 : -1;
}

function zwei(n) { return (n < 10 ? "0" : "") + n; }

// Tag als "2026-12-25", so wie ihn auch Python schreibt
function schluessel(d) { return d.getFullYear() + "-" + zwei(d.getMonth() + 1) + "-" + zwei(d.getDate()); }

function ausSchluessel(s) {
    const t = s.split("-").map(Number);
    return new Date(t[0], t[1] - 1, t[2]);
}

// So schreibt man hier ein Datum. In anderen Sprachen steht auch einmal der Monat vorn.
const datumsform = ["T.M.", "T.M.J"];
function kurzdatum(d, mitJahr) {
    return datumsform[mitJahr ? 1 : 0].replace("T", d.getDate()).replace("M", d.getMonth() + 1).replace("J", d.getFullYear());
}

// "24.12.2026", "24.12." oder "24/12" -> [Tag, Monat, Jahr oder ""]; null, wenn es keins ist. Mit Punkten steht der Tag immer vorn.
function tagUndMonat(text) {
    const m = /^\s*(\d{1,2})(?:\.\s*(\d{1,2})\.?|\/(\d{1,2})\/?)\s*(\d{4}|\d{2})?\s*$/.exec(text);
    if (!m) return null;
    return m[3] && datumsform[1].indexOf("M") < datumsform[1].indexOf("T") ? [Number(m[3]), Number(m[1]), m[4] || ""] : [Number(m[1]), Number(m[2] || m[3]), m[4] || ""];
}

// Ganze Tage zwischen zwei Daten; mittags gerechnet, damit die Zeitumstellung nicht stört
function tageBis(von, bis) {
    return Math.round((new Date(bis.getFullYear(), bis.getMonth(), bis.getDate(), 12) - new Date(von.getFullYear(), von.getMonth(), von.getDate(), 12)) / 864e5);
}

function vor(sekunden, jetzt) {
    if (!sekunden) return "";
    const s = Math.max(0, jetzt.getTime() / 1000 - sekunden), d = new Date(sekunden * 1000);
    if (s < 60) return "gerade eben";
    if (s < 3600) return "vor " + Math.floor(s / 60) + " Min.";
    const n = tageBis(d, jetzt);
    if (n === 0) return zwei(d.getHours()) + ":" + zwei(d.getMinutes()) + " Uhr";
    if (n === 1) return "gestern";
    if (n < 7) return "vor " + n + " Tagen";
    return kurzdatum(d, d.getFullYear() !== jetzt.getFullYear());
}

// Wann etwas in den nächsten Tagen so weit ist: "22:26 Uhr", "Montag, 20:16 Uhr" oder "24.12."
function ab(sekunden, jetzt) {
    const d = new Date(sekunden * 1000), n = tageBis(jetzt, d), uhr = zwei(d.getHours()) + ":" + zwei(d.getMinutes()) + " Uhr";
    return n <= 0 ? uhr : n < 7 ? tage[d.getDay()] + ", " + uhr : kurzdatum(d, false);
}

function tagname(s, jetzt) {
    const d = ausSchluessel(s), n = tageBis(jetzt, d);
    return n === 0 ? "Heute" : n === 1 ? "Morgen" : tage[d.getDay()] + ", " + kurzdatum(d, false);
}

// "24.12.2026", "24.12." oder "2026-12-24" -> Schlüssel; leer, wenn es kein Datum ist
function lies(text, jetzt) {
    let m = /^\s*\d+\.\s*\d+\s*$/.test(text) ? null : tagUndMonat(text), t;
    if (m) t = [m[2] ? Number(m[2]) + (m[2].length === 2 ? 2000 : 0) : 0, m[1], m[0]];
    else if ((m = /^\s*(\d{4})-(\d{1,2})-(\d{1,2})\s*$/.exec(text))) t = [Number(m[1]), Number(m[2]), Number(m[3])];
    else return "";
    if (!t[0]) {
        t[0] = jetzt.getFullYear();
        if (tageBis(jetzt, new Date(t[0], t[1] - 1, t[2])) < 0) t[0] += 1;
    }
    const d = new Date(t[0], t[1] - 1, t[2]);
    return d.getMonth() === t[1] - 1 && d.getDate() === t[2] ? schluessel(d) : "";
}

// "15:30", "15.30", "1530" oder "15" -> "15:30"; null, wenn es keine Uhrzeit ist
function uhrzeit(text) {
    const m = /^\s*(\d{1,2})(?:[:.]?(\d{2}))?(?:\s*uhr)?\s*$/i.exec(text);
    if (text.trim() === "") return "";
    return m && Number(m[1]) < 24 && Number(m[2] || 0) < 60 ? zwei(Number(m[1])) + ":" + (m[2] || "00") : null;
}

// Kalenderwoche nach ISO 8601: Es zählt der Donnerstag.
function woche(d) {
    const t = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 3 - (d.getDay() + 6) % 7);
    return 1 + Math.floor(tageBis(new Date(t.getFullYear(), 0, 1), t) / 7);
}

const wetter = {
    0: ["Klar", "sonne", ""], 1: ["Fast klar", "sonne", ""], 2: ["Ein paar Wolken", "halb", ""], 3: ["Bewölkt", "wolke", ""],
    45: ["Nebel", "nebel", ""], 48: ["Nebel mit Reif", "nebel", ""],
    51: ["Nieselregen", "wolke", "tropfen"], 53: ["Nieselregen", "wolke", "tropfen"], 55: ["Nieselregen", "wolke", "tropfen"],
    56: ["Glatteis möglich", "wolke", "tropfen"], 57: ["Glatteis möglich", "wolke", "tropfen"],
    61: ["Leichter Regen", "wolke", "tropfen"], 63: ["Regen", "wolke", "tropfen"], 65: ["Starker Regen", "wolke", "tropfen"],
    66: ["Glatteis möglich", "wolke", "tropfen"], 67: ["Glatteis möglich", "wolke", "tropfen"],
    71: ["Leichter Schnee", "wolke", "flocken"], 73: ["Schnee", "wolke", "flocken"], 75: ["Viel Schnee", "wolke", "flocken"], 77: ["Schneegriesel", "wolke", "flocken"],
    80: ["Regenschauer", "halb", "tropfen"], 81: ["Regenschauer", "halb", "tropfen"], 82: ["Starke Schauer", "wolke", "tropfen"],
    85: ["Schneeschauer", "halb", "flocken"], 86: ["Schneeschauer", "wolke", "flocken"],
    95: ["Gewitter", "wolke", "blitz"], 96: ["Gewitter mit Hagel", "wolke", "blitz"], 97: ["Starkes Gewitter", "wolke", "blitz"], 99: ["Gewitter mit Hagel", "wolke", "blitz"]
};
function wetterart(code) { return wetter[code] || ["", "wolke", ""]; }

// "12,50", "1.234,5" oder "3" -> Cent; null, wenn es kein Betrag ist
function cent(text) {
    let t = text.replace(/[€$£\s]/g, "");
    if (!/^\d{1,3}([.,']?\d{3})*([.,]\d{1,2})?$|^\d+([.,]\d{1,2})?$/.test(t)) return null;
    const m = /^(.*?)(?:[.,](\d{1,2}))?$/.exec(t);
    const n = Number(m[1].replace(/[.,']/g, "")) * 100 + Number(((m[2] || "") + "00").slice(0, 2));
    return n <= 1e11 ? n : null;
}

// 1250 -> "12,50"; ganze Beträge ohne Nachkommastellen
function betrag(cent) {
    const a = Math.abs(cent);
    let ganz = String(Math.floor(a / 100));
    for (let i = ganz.length - 3; i > 0; i -= 3) ganz = ganz.slice(0, i) + "." + ganz.slice(i);      // Qt setzt beim Ersetzen ohne Zeichen doppelte Punkte
    return (cent < 0 ? "−" : "") + ganz + (a % 100 ? "," + zwei(a % 100) : "");
}

// "heute", "in 3 Tagen", "seit 2 Tagen"
function bis(tag, heute) {
    const n = tageBis(ausSchluessel(heute), ausSchluessel(tag));
    return n === 0 ? "heute" : n === 1 ? "morgen" : n === -1 ? "seit gestern" : n < 0 ? "seit " + -n + " Tagen" : "in " + n + " Tagen";
}

function plus(tag, n) { const d = ausSchluessel(tag); d.setDate(d.getDate() + n); return schluessel(d); }
