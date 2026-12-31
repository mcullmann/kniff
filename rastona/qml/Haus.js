.pragma library
.import "Worte.js" as Worte

// Schwarz oder Weiß, je nachdem was auf der Farbe besser zu lesen ist
function kontrast(c) { return .299 * c.r + .587 * c.g + .114 * c.b > .62 ? "#1a1a1a" : "#ffffff"; }

function datei(pfad) { return pfad ? "file://" + pfad.split("/").map(encodeURIComponent).join("/") : ""; }

function dauer(s) {
    s = Math.max(0, Math.round(s));
    const m = Math.floor(s / 60), h = Math.floor(m / 60);
    return h ? h + ":" + Worte.zwei(m % 60) + ":" + Worte.zwei(s % 60) : m + ":" + Worte.zwei(s % 60);
}

// Zeitpunkte und ablaufende Zeiten schreibt die Oberfläche aus, alles andere steht schon in Worten da.
function zustand(d, jetzt) {
    if (d.ende) return dauer(d.ende - jetzt.getTime() / 1000);
    if (!d.zeitpunkt) return d.text;
    const t = new Date(d.zeitpunkt * 1000), uhr = Worte.zwei(t.getHours()) + ":" + Worte.zwei(t.getMinutes());
    return Worte.tageBis(jetzt, t) === 0 ? uhr : Worte.kurzdatum(t, t.getFullYear() !== jetzt.getFullYear()) + ", " + uhr;
}

function rund(x) { return String(Math.round(x * 100) / 100).replace(".", Qt.locale().decimalPoint); }
