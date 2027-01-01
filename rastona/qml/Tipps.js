.pragma library

// Alle Tricks an einer Stelle. Daraus entstehen Lerntipps, Tastaturkarte, Befehlsfeld und Trick-Sammlung.
// Jeder Trick nennt nur Tasten, die auch wirklich belegt sind: hier die Vorgaben, belegt() setzt eigene ein.
//   name    so heißt er im Befehlsfeld und in der Sammlung
//   text    Satz hinter den Tasten im Lerntipp
//   ab      so viele offene Fenster müssen da sein, damit der Tipp gerade nützt
//           „3 Finger“ steht für Gesten auf dem Touchpad; diese Tricks erscheinen nur mit passendem Gerät (gesten.py)
//   nurSelbst  gilt nicht, solange sich die Fenster selbst ordnen
//   aktion  was K.tue() ausführt; ohne sie erscheint er nicht im Befehlsfeld
var alle = [
    { id: "links", tasten: ["Win", "←"], name: "Fenster nach links", text: "schiebt das Fenster nach links", ab: 1, aktion: "links" },
    { id: "rechts", tasten: ["Win", "→"], name: "Fenster nach rechts", text: "schiebt das Fenster nach rechts", ab: 1, aktion: "rechts" },
    { id: "hilfe", tasten: ["Win"], name: "Alle Tasten sehen", text: "gedrückt halten: So siehst du alle Tasten", ab: 0 },
    { id: "zweivier", tasten: ["Win", "Z"], name: "1, 2 oder 4 Fenster zeigen", text: "zeigt 4 Fenster, dann 2, dann nur eins", ab: 2, nurSelbst: true, aktion: "zwei-vier" },
    { id: "obenlinks", tasten: ["Win", "Q"], name: "Fenster nach oben links", text: "legt das Fenster oben links ab", ab: 2, aktion: "obenlinks" },
    { id: "obenrechts", tasten: ["Win", "W"], name: "Fenster nach oben rechts", text: "legt das Fenster oben rechts ab", ab: 2, aktion: "obenrechts" },
    { id: "untenlinks", tasten: ["Win", "A"], name: "Fenster nach unten links", text: "legt das Fenster unten links ab", ab: 2, aktion: "untenlinks" },
    { id: "untenrechts", tasten: ["Win", "S"], name: "Fenster nach unten rechts", text: "legt das Fenster unten rechts ab", ab: 2, aktion: "untenrechts" },
    { id: "ablage", tasten: ["Win", "V"], name: "Alles Kopierte zeigen", text: "zeigt alles, was du kopiert hast", ab: 0, aktion: "ablage" },
    { id: "nummer", tasten: ["Win", "1"], name: "Programm aus der Leiste öffnen", text: "öffnet das erste Programm in der Leiste", ab: 0 },
    { id: "ueberblick", tasten: ["Win", "Tab"], name: "Alle Fenster auf einmal sehen", text: "zeigt alle Fenster. Eine Ziffer springt hin", ab: 2, aktion: "ueberblick" },
    { id: "schublade", tasten: ["Win", "^"], name: "Schublade auf und zu", text: "öffnet die Schublade, zum Beispiel für Musik", ab: 1, aktion: "schublade" },
    { id: "schubladenwahl", tasten: ["Win", "Umschalt", "^"], name: "Schublade neu füllen", text: "legt etwas anderes in die Schublade", ab: 2, aktion: "schubladenwahl" },
    { id: "stapeln", tasten: ["Win", "G"], name: "Fenster stapeln", text: "stapelt Fenster mit Reitern an einem Platz", ab: 3, aktion: "stapeln" },
    { id: "blaettern", tasten: ["Win", "Bild ab"], name: "Im Stapel blättern", text: "blättert im Fensterstapel", ab: 99, aktion: "reiter-vor" },
    { id: "entstapeln", tasten: ["Win", "Umschalt", "G"], name: "Fenster vom Stapel nehmen", text: "nimmt das Fenster vom Stapel", ab: 99, aktion: "entstapeln" },
    { id: "text", tasten: ["Win", "Umschalt", "T"], name: "Text aus einem Bild kopieren", text: "kopiert Text aus einem Bild", ab: 1, aktion: "text" },
    { id: "diktieren", tasten: ["Win", "H"], name: "Sprechen statt tippen", text: "gedrückt halten und sprechen: Rastona schreibt mit", ab: 1 },
    { id: "diktiertippen", tasten: ["Win", "H"], name: "Sprechen statt tippen", text: "drücken, sprechen, noch einmal drücken: Rastona schreibt es auf", ab: 1 },
    { id: "paare", tasten: ["Win", "←"], name: "Zwei Fenster als Paar", text: "fragt danach, welches Fenster daneben soll", ab: 2, nurSelbst: true },
    { id: "schreibtisch", tasten: ["Win", "D"], name: "Schreibtisch zeigen", text: "zeigt den Schreibtisch", ab: 2, aktion: "schreibtisch" },
    { id: "suche", tasten: ["Win"], name: "Startmenü öffnen und lostippen", text: "drücken und lostippen: So findest du alles", ab: 0 },
    { id: "befehle", tasten: ["Win", "Leertaste"], name: "Befehl eintippen", text: "öffnet das Befehlsfeld", ab: 0 },
    { id: "lupe", tasten: ["Win", "+"], name: "Lupe", text: "zeigt groß, was unter der Maus ist", ab: 0, aktion: "lupe" },
    { id: "vorlesen", tasten: ["Win", "Umschalt", "H"], name: "Markierten Text vorlesen", text: "liest dir vor, was du markiert hast", ab: 1, aktion: "vorlesen" },
    { id: "leichter", tasten: ["Win", "Strg", "U"], name: "Leichter bedienen", text: "hilft, wenn Sehen, Hören oder Tippen schwerfällt", ab: 0, aktion: "einstellungen-hilfe" },
    { id: "karte", tasten: ["Win", "K"], name: "Tastaturkarte zeigen", text: "zeigt die Tastaturkarte", ab: 0, aktion: "karte" },
    { id: "skin", tasten: ["Win", "Y"], name: "Skins wählen und anpassen", text: "öffnet die Skins", ab: 0, aktion: "skins" },
    { id: "gross", tasten: ["Win", "↑"], name: "Fenster ganz groß", text: "macht das Fenster ganz groß", ab: 1, aktion: "oben" },
    { id: "klein", tasten: ["Win", "↓"], name: "Fenster wieder kleiner", text: "macht das Fenster wieder kleiner", ab: 1, aktion: "unten" },
    { id: "tauschen", tasten: ["Win", "Umschalt", "→"], name: "Zwei Fenster tauschen", text: "tauscht zwei Fenster", ab: 2, aktion: "tausche-rechts" },
    { id: "ordnen", tasten: ["Win", "O"], name: "Fenster ordnen sich selbst", text: "lässt die Fenster sich selbst ordnen, noch einmal: aus", ab: 3, aktion: "ordnen" },
    { id: "nachbar", tasten: ["Win", "Alt", "→"], name: "Zum rechten Fenster", text: "wechselt zum Fenster rechts daneben", ab: 2, aktion: "zu-rechts" },
    { id: "setups", tasten: ["Win", "U"], name: "Setups: alles auf einmal öffnen", text: "merkt sich deine Fenster und öffnet sie später alle auf einmal", ab: 3, aktion: "setups" },
    { id: "schnell", tasten: ["Win", "N"], name: "WLAN, Ton und Helligkeit", text: "zeigt WLAN, Ton und Helligkeit", ab: 0, aktion: "schnell" },
    { id: "zeit", tasten: ["Win", "C"], name: "Kalender, Wetter und Widgets", text: "zeigt Kalender, Wetter und deine Widgets", ab: 0, aktion: "zeit" },
    { id: "einstellungen", tasten: ["Win", "I"], name: "Einstellungen öffnen", text: "öffnet alle Einstellungen", ab: 0, aktion: "einstellungen" },
    { id: "ausschnitt", tasten: ["Win", "Umschalt", "S"], name: "Bildschirmfoto von einem Bereich", text: "fotografiert einen Bereich vom Bildschirm", ab: 0, aktion: "ausschnitt" },
    { id: "bemalen", tasten: ["Win", "Umschalt", "M"], name: "Bildschirmfoto bemalen", text: "macht ein Foto, auf das du malen kannst", ab: 1, aktion: "bemalen" },
    { id: "schirmmalen", tasten: ["Win", "Umschalt", "P"], name: "Auf dem Bildschirm malen", text: "lässt dich auf den Bildschirm malen", ab: 2, aktion: "schirmmalen" },
    { id: "film", tasten: ["Win", "Umschalt", "R"], name: "Bildschirm aufnehmen", text: "macht ein Video von deinem Bildschirm", ab: 1, aktion: "film" },
    { id: "dateien", tasten: ["Win", "E"], name: "Meine Dateien öffnen", text: "öffnet deine Dateien", ab: 0, aktion: "dateien" },
    { id: "terminal", tasten: ["Win", "T"], name: "Terminal öffnen", text: "öffnet ein Terminal für Befehle", ab: 99, aktion: "terminal" },
    { id: "server", tasten: ["Win", "Strg", "1"], name: "Ersten Server öffnen", text: "öffnet den ersten Server im Terminal", ab: 99, aktion: "server-1" },
    { id: "sperren", tasten: ["Win", "L"], name: "Bildschirm sperren", text: "sperrt den Bildschirm, wenn du weggehst", ab: 0, aktion: "sperren" },
    { id: "bildschirme", tasten: ["Win", "P"], name: "Zweiter Bildschirm oder Beamer", text: "", ab: 99, aktion: "bildschirme" },
    { id: "zeichen", tasten: ["Win", "."], name: "Smileys und Zeichen", text: "zeigt Smileys und besondere Zeichen", ab: 1, aktion: "zeichen" },
    { id: "schnellmenue", tasten: ["Win", "X"], name: "Schnellmenü am Startknopf", text: "öffnet das Schnellmenü am Startknopf", ab: 99, aktion: "schnellmenue" },
    { id: "aufgaben", tasten: ["Strg", "Umschalt", "Esc"], name: "Laufende Programme beenden", text: "hilft, wenn ein Programm hängt", ab: 99, aktion: "aufgaben" },
    { id: "wischflaeche", tasten: ["3 Finger", "←"], name: "Auf dem Touchpad: nächste Arbeitsfläche", text: "auf dem Touchpad wischen: nächste Arbeitsfläche", ab: 1 },
    { id: "wischalle", tasten: ["3 Finger", "↑"], name: "Auf dem Touchpad: alle Fenster sehen", text: "auf dem Touchpad wischen: zeigt alle Fenster", ab: 2 },
    { id: "wischfenster", tasten: ["4 Finger", "←"], name: "Auf dem Touchpad: Fenster nach links", text: "auf dem Touchpad wischen: schiebt das Fenster", ab: 1 },
    { id: "spielmodus", tasten: ["Win", "F"], name: "Spielmodus an und aus", text: "gibt volle Kraft zum Spielen, und nichts stört", ab: 99, aktion: "spielmodus" },
    { id: "neustart", tasten: [], name: "Rastona neu laden", text: "", ab: 99, aktion: "neustart" },
    { id: "tricks", tasten: [], name: "Trick-Sammlung zeigen", text: "", ab: 99, aktion: "tricks" },
    { id: "rundgang", tasten: [], name: "Rundgang noch einmal machen", text: "", ab: 99, aktion: "rundgang" },
    { id: "ki", tasten: ["Win", "Umschalt", "J"], name: "KI: was darf sie?", text: "", ab: 99, aktion: "ki" },
    { id: "kistart", tasten: ["Win", "J"], name: "KI-Helfer starten", text: "", ab: 99, aktion: "ki-start" },
    { id: "sprachsteuerung", tasten: ["Win", "Umschalt", "Leertaste"], name: "Mit dem Rechner sprechen", text: "", ab: 99, aktion: "sprachsteuerung" },
    { id: "kieinfach", tasten: ["Win", "Umschalt", "E"], name: "KI: Text in leichter Sprache", text: "", ab: 99, aktion: "ki-einfach" },
    { id: "kibild", tasten: ["Win", "Umschalt", "B"], name: "KI: Was ist auf dem Bild?", text: "", ab: 99, aktion: "ki-bild" },
    { id: "kifrage", tasten: ["Win", "Umschalt", "F"], name: "KI zu markiertem Text fragen", text: "", ab: 99, aktion: "ki-frage" },
    { id: "kiaus", tasten: ["Win", "Esc"], name: "KI sofort ausschalten", text: "", ab: 99, aktion: "ki-aus" },
];

// Tricks ohne eigene Aktion im Befehlsfeld, deren Taste sich trotzdem ändern lässt
var tastenwie = { nummer: "programm-1", befehle: "befehle", diktieren: "diktat:halten", diktiertippen: "diktat:tippen", paare: "links",
    wischflaeche: "geste:flaeche-vor", wischalle: "geste:ueberblick", wischfenster: "geste:links" };       // nur mit passendem Touchpad (gesten.py)

// Alle Tricks mit den Tasten, die gerade gelten (Werk.tasten: Aktion -> Tasten). Ohne Taste kein Lerntipp.
function belegt(plan) {
    return alle.map(t => {
        const a = t.aktion || tastenwie[t.id];
        return !a || t.tasten.length === 0 ? t : Object.assign({}, t, { tasten: plan[a] || [] });
    });
}

function passende(gelernt, fenster, plan, ordnet) {
    return belegt(plan).filter(t => t.tasten.length > 0).filter(t => gelernt.indexOf(t.id) < 0 && fenster >= t.ab && !(ordnet && t.nurSelbst));
}

// Alles, was man lernen kann
function lernbar(plan) {
    return belegt(plan).filter(t => t.tasten.length > 0 && t.text !== "");
}

// Was Win und diese Taste tun, oder null. Ziffern nennen das Programm, das gerade an dieser Stelle der Leiste liegt.
//   liste      Werk.tastenliste; damit erklärt die Karte auch Tasten, zu denen es keinen eigenen Trick gibt
//   programm   Funktion: Nummer -> Name des Programms in der Leiste oder ""
function fuerTaste(taste, plan, liste, programm) {
    const trick = belegt(plan).find(t => t.id !== "nummer" && t.tasten.length === 2 && t.tasten[0] === "Win" && t.tasten[1] === taste);
    if (trick) return trick;
    for (const g of liste || []) for (const z of g.zeilen) for (const k of z.tasten) {
        if (k.zeigt.length !== 2 || k.zeigt[0] !== "Win" || k.zeigt[1] !== taste) continue;
        const nr = /^programm-(\d)$/.exec(z.aktion);
        if (!nr) return { id: z.aktion, tasten: k.zeigt, name: z.name, text: z.name };
        const wer = programm ? programm(Number(nr[1])) : "";
        return { id: "nummer", tasten: k.zeigt, name: z.name,
                 text: wer ? "öffnet „" + wer + "“, das " + STELLEN[nr[1]] + " Programm in der Leiste" : "öffnet das " + STELLEN[nr[1]] + " Programm in der Leiste. Da liegt noch keins" };
    }
    return null;
}
var STELLEN = ["", "erste", "zweite", "dritte", "vierte", "fünfte", "sechste", "siebte", "achte", "neunte"];
