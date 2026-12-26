.pragma library

// Lupe wie in einem Dock: Unter der Maus wächst ein Bild am stärksten, zu den Nachbarn hin läuft es weich aus.
// Alle Orte zählen entlang der Leiste. Die Knöpfe selbst bleiben stehen, nur ihre Bilder wachsen und rücken
// auseinander; sonst liefe der Knopf unter der Maus weg und die Leiste zitterte.
var aus = { gross: 1, weiter: 0 };

function engpass(breit, bild, staerke) {
    return staerke > 1 ? Math.max(0, 1 - (breit - bild) / (bild * (staerke - 1))) : 0;
}
// So weit rücken die äußersten Bilder höchstens nach außen. Diesen Platz hält die Leiste an beiden Enden frei.
function luft(breit, bild, nachbarn, staerke) {
    return Math.ceil(engpass(breit, bild, staerke) * bild / breit * (staerke - 1) * breit * (nachbarn + .5) / 2 + bild * (staerke - 1) * .15);
}

// mitte: Mitte des Knopfs, breit: seine Breite, bild: Breite des Bilds darin, von/bis: weiter darf kein Bild rücken
function mass(mitte, breit, bild, maus, nachbarn, staerke, von, bis) {
    const reichweite = breit * (nachbarn + .5), t = Math.max(-reichweite, Math.min(reichweite, mitte - maus));
    const c = Math.cos(Math.PI * t / 2 / reichweite), gross = 1 + (staerke - 1) * c * c;
    // Der Abstand zwischen den Bildern fängt einen Teil des Wachsens auf; nur der Rest schiebt die Nachbarn zur Seite.
    let weiter = engpass(breit, bild, staerke) * bild / breit * (staerke - 1) * (t / 2 + reichweite / 2 / Math.PI * Math.sin(Math.PI * t / reichweite));
    const halb = bild * gross / 2;
    weiter = Math.max(Math.min(0, von + halb - mitte), Math.min(Math.max(0, bis - halb - mitte), weiter));
    return { gross: gross, weiter: weiter };
}
