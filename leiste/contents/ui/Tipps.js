.pragma library

// Alle Tricks an einer Stelle. Daraus entstehen Lerntipps, Tastaturkarte, Befehlsfeld und Trick-Sammlung.
// Jeder Trick nennt nur Tasten, die auch wirklich belegt sind.
//   name    so heißt er im Befehlsfeld und in der Sammlung
//   text    Satz hinter den Tasten im Lerntipp
//   ab      so viele offene Fenster müssen da sein, damit der Tipp gerade nützt
//   aktion  [Komponente, Kürzel] von Plasma oder [Bereich] der eigenen Leiste; ohne sie erscheint er nicht im Befehlsfeld
var alle = [
    { id: "links", tasten: ["Win", "←"], name: "Fenster nach links", text: "schiebt das Fenster nach links", ab: 1, aktion: ["kwin", "Window Quick Tile Left"] },
    { id: "rechts", tasten: ["Win", "→"], name: "Fenster nach rechts", text: "schiebt das Fenster nach rechts", ab: 1, aktion: ["kwin", "Window Quick Tile Right"] },
    { id: "hilfe", tasten: ["Win"], name: "Alle Tasten sehen", text: "gedrückt halten: So siehst du alle Tasten", ab: 0 },
    { id: "zweivier", tasten: ["Win", "Z"], name: "2 oder 4 Fenster nebeneinander", text: "wechselt zwischen 2 und 4 Fenstern", ab: 2, aktion: ["kwin", "kniff-zwei-vier"] },
    { id: "obenlinks", tasten: ["Win", "Q"], name: "Fenster nach oben links", text: "legt das Fenster oben links ab", ab: 2, aktion: ["kwin", "kniff-Q"] },
    { id: "obenrechts", tasten: ["Win", "W"], name: "Fenster nach oben rechts", text: "legt das Fenster oben rechts ab", ab: 2, aktion: ["kwin", "kniff-W"] },
    { id: "untenlinks", tasten: ["Win", "A"], name: "Fenster nach unten links", text: "legt das Fenster unten links ab", ab: 2, aktion: ["kwin", "kniff-A"] },
    { id: "untenrechts", tasten: ["Win", "S"], name: "Fenster nach unten rechts", text: "legt das Fenster unten rechts ab", ab: 2, aktion: ["kwin", "kniff-S"] },
    { id: "ablage", tasten: ["Win", "V"], name: "Alles Kopierte zeigen", text: "zeigt alles, was du kopiert hast", ab: 0, aktion: ["ablage"] },
    { id: "nummer", tasten: ["Win", "1"], name: "Programm aus der Leiste öffnen", text: "öffnet das erste Programm in der Leiste", ab: 0 },
    { id: "naechstes", tasten: ["Win", "Tab"], name: "Zum nächsten Fenster", text: "springt zum nächsten Fenster", ab: 2 },
    { id: "schreibtisch", tasten: ["Win", "D"], name: "Schreibtisch zeigen", text: "zeigt den Schreibtisch", ab: 2, aktion: ["kwin", "Show Desktop"] },
    { id: "suche", tasten: ["Win"], name: "Startmenü öffnen und lostippen", text: "drücken und lostippen: So findest du alles", ab: 0 },
    { id: "befehle", tasten: ["Win", "Leertaste"], name: "Befehl eintippen", text: "öffnet das Befehlsfeld", ab: 0 },
    { id: "karte", tasten: ["Win", "K"], name: "Tastaturkarte zeigen", text: "zeigt die Tastaturkarte", ab: 0, aktion: ["karte"] },
    { id: "skin", tasten: ["Win", "Y"], name: "Skins wählen und anpassen", text: "öffnet die Skins", ab: 0, aktion: ["skins"] },
    { id: "tricks", tasten: [], name: "Trick-Sammlung zeigen", text: "", ab: 99, aktion: ["tricks"] }
];

function passende(gelernt, fenster) {
    return alle.filter(t => gelernt.indexOf(t.id) < 0 && fenster >= t.ab);
}

// Alles, was man lernen kann
function lernbar() {
    return alle.filter(t => t.tasten.length > 0);
}

function fuerTaste(taste) {
    return alle.find(t => t.tasten.length === 2 && (t.tasten[1] === taste || (t.id === "nummer" && /^[1-9]$/.test(taste)))) || null;
}
