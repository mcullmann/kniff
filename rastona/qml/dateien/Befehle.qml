import QtQuick

// Alle Befehle an einer Stelle: Tasten, Befehlspalette und Menüs lesen von hier. „nerd“ gibt es erst mit den Werkzeugen für Experten.
QtObject {
    id: b
    property var i                  // der Inhalt des Fensters
    readonly property var w: D.werte
    readonly property string aktionen: JSON.stringify(w.aktionen)       // als Text, damit nicht jede andere Einstellung alles neu anlegt
    readonly property var alle: {
        const f = i.fenster;
        return [
            { id: "reiterneu", immer: true, name: "Neuer Reiter", zeichen: "neureiter", tasten: ["Ctrl+T"], tu: () => f.neuerReiter(i.blick.uri) },
            { id: "reiterzu", immer: true, name: "Reiter schließen", zeichen: "zu", tasten: ["Ctrl+W"], tu: () => f.geteilt ? f.schliesseFeld(f.jetzt) : f.schliesseReiter(f.aktuell) },
            { id: "reiterwieder", immer: true, name: "Geschlossenen Reiter wieder öffnen", zeichen: "widerruf", tasten: ["Ctrl+Shift+T"], tu: () => f.wiederReiter() },
            { id: "reitervor", immer: true, name: "Nächster Reiter", zeichen: "rechts", tasten: ["Ctrl+Tab", "Ctrl+PgDown", "Alt+PgDown"], tu: () => f.wechsle(1) },
            { id: "reiterzurueck", immer: true, name: "Voriger Reiter", zeichen: "links", tasten: ["Ctrl+Shift+Tab", "Ctrl+Backtab", "Ctrl+PgUp", "Alt+PgUp"], tu: () => f.wechsle(-1) },
            { id: "terminalneu", immer: true, name: "Terminal als Reiter", zeichen: "terminal", tasten: ["Alt+T"], tu: () => f.neuerGast("terminal") },
            { id: "browserneu", immer: true, name: "Browser als Reiter", zeichen: "welt", tasten: ["Alt+B"], tu: () => f.neuerGast("browser") },
            { id: "halbieren", immer: true, name: "Halbieren", zeichen: "seitenblick", tasten: ["Ctrl+Shift+2"], tu: () => f.ordne(2) },
            { id: "vierteln", immer: true, name: "Vierteln", zeichen: "kacheln", tasten: ["Ctrl+Shift+4"], tu: () => f.ordne(4) },
            { id: "eins", immer: true, name: "Nicht mehr teilen", zeichen: "fenster", tasten: ["Ctrl+Shift+1"], geht: () => f.geteilt, tu: () => f.ordne(1) },
            { id: "andere", immer: true, name: "Ins nächste Feld wechseln", zeichen: "rechts", tasten: ["F6"], geht: () => f.geteilt, tu: () => f.naechstes(1) },
            { id: "fensterneu", immer: true, name: "Neues Fenster", zeichen: "fenster", tasten: ["Ctrl+N"], tu: () => D.fensterFuer(i.blick.uri) },
            { id: "zurueck", name: "Zurück", zeichen: "links", tasten: ["Alt+Left", "Back"], tu: () => i.blick.zurueck() },
            { id: "vor", name: "Vor", zeichen: "rechts", tasten: ["Alt+Right", "Forward"], tu: () => i.blick.vor() },
            { id: "hoch", name: "Eine Ebene höher", zeichen: "aufwaerts", tasten: ["Alt+Up"], tu: () => i.blick.hoch() },
            { id: "start", name: "Zur Startseite", zeichen: "heim", tasten: ["Alt+Home"], tu: () => i.blick.gehe("rastona:start") },
            { id: "neuladen", name: "Neu laden", zeichen: "neustart", tasten: ["F5", "Ctrl+R"], tu: () => i.blick.neuLaden() },
            { id: "pfad", name: "Pfad eintippen", zeichen: "text", tasten: ["Ctrl+L", "F4", "Alt+D"], tu: () => i.tippePfad() },
            { id: "suche", name: "Suchen", zeichen: "lupe", tasten: ["Ctrl+F"], laie: ["F3"], tu: () => i.sucheAn() },
            { id: "ordnerneu", name: "Neuer Ordner", zeichen: "neuordner", tasten: ["Ctrl+Shift+N"], tu: () => { if (i.darf) D.neu(i.blick, "ordner", ""); } },
            { id: "versteckte", name: "Versteckte Dateien zeigen", zeichen: "auge", tasten: ["Ctrl+H"], tu: () => D.setze("versteckte", !w.versteckte) },
            { id: "fresser", name: "Was braucht hier Platz?", zeichen: "kacheln", tasten: [], geht: () => i.blick.uri.startsWith("file:"), tu: () => D.fresser(i.blick.uri) },
            { id: "netzlaufwerk", name: "Netzlaufwerk hinzufügen …", zeichen: "welt", tasten: [], tu: () => i.netzlaufwerk() },
            { id: "kacheln", name: "Ansicht: Kacheln", zeichen: "kacheln", tasten: ["Ctrl+1"], tu: () => i.blick.setzeAnsicht("kacheln") },
            { id: "liste", name: "Ansicht: Liste", zeichen: "liste", tasten: ["Ctrl+2"], tu: () => i.blick.setzeAnsicht("liste") },
            { id: "galerie", name: "Ansicht: Große Bilder", zeichen: "galerie", tasten: ["Ctrl+3"], tu: () => i.blick.setzeAnsicht("galerie") },
            { id: "vorschau", name: "Vorschau an der Seite", zeichen: "seitenblick", tasten: ["Alt+P"], tu: () => D.setze("blick", !w.blick) },
            { id: "groesser", name: "Größere Kacheln", zeichen: "plus", tasten: ["Ctrl++", "Ctrl+="], tu: () => D.setze("groesse", Math.min(256, w.groesse + 16)) },
            { id: "kleiner", name: "Kleinere Kacheln", zeichen: "klein", tasten: ["Ctrl+-"], tu: () => D.setze("groesse", Math.max(48, w.groesse - 16)) },
            { id: "ganz", name: "Fenster vergrößern", zeichen: "gross", tasten: ["F11"], tu: () => f.gross ? f.showNormal() : f.showMaximized() },
            { id: "hilfe", name: "Tasten zeigen", zeichen: "tastatur", tasten: ["F1"], tu: () => i.zeigeTasten() },
            { id: "erweitert", name: "Erweitert", zeichen: "regler", tasten: ["Ctrl+,"], tu: () => i.zeigeErweitert() },

            { id: "palette", nerd: true, name: "Befehlspalette", zeichen: "lupe", tasten: ["Ctrl+Shift+P"], tu: () => i.zeigePalette() },
            { id: "geteilt", nerd: true, name: "Denselben Ordner noch einmal daneben", zeichen: "seitenblick", tasten: ["F3"], tu: () => { if (f.geteilt) f.ordne(1); else f.danebenDazu("ordner"); } },
            { id: "drueben", nerd: true, name: "Hierher auch in der anderen Hälfte", zeichen: "ordner", tasten: [], geht: () => !!f.drueben, tu: () => f.drueben.gehe(i.blick.uri) },
            { id: "kopierdrueben", nerd: true, name: "In die andere Hälfte kopieren", zeichen: "kopieren", tasten: ["Shift+F5"], geht: () => !!f.drueben && i.uris.length > 0 && f.drueben.schreibbar, tu: () => D.uebertrage("kopieren", i.uris, f.drueben.uri) },
            { id: "schiebdrueben", nerd: true, name: "In die andere Hälfte verschieben", zeichen: "rechts", tasten: ["Shift+F6"], geht: () => !!f.drueben && i.uris.length > 0 && f.drueben.schreibbar, tu: () => D.uebertrage("verschieben", i.uris, f.drueben.uri) },
            { id: "vergleich", nerd: true, name: "Beide Hälften vergleichen", zeichen: "teilen", tasten: [], geht: () => !!f.drueben, tu: () => D.vergleiche(f.blick, f.drueben) },
            { id: "filter", nerd: true, name: "Diesen Ordner filtern", zeichen: "lupe", tasten: ["Ctrl+Shift+F"], tu: () => i.filtere() },
            { id: "muster", nerd: true, name: "Nach Muster auswählen", zeichen: "haken", tasten: ["Ctrl+S"], tu: () => i.waehleMuster() },
            { id: "umkehren", name: "Auswahl umkehren", zeichen: "neustart", tasten: ["Ctrl+I"], tu: () => i.blick.kehreUm() },
            { id: "umbenenner", nerd: true, name: "Mit Muster umbenennen", zeichen: "umbenennen", tasten: ["Shift+F2"], geht: () => i.uris.length > 0 && i.aendern, tu: () => i.zeigeUmbenenner() },
            { id: "etikett", nerd: true, name: "Etiketten setzen", zeichen: "fahne", tasten: ["Ctrl+E"], geht: () => i.uris.length > 0, tu: () => i.etikettiere() },
            { id: "verknuepfen", nerd: true, name: "Verknüpfung hier anlegen", zeichen: "kabel", tasten: ["Ctrl+Shift+M"], geht: () => i.darf && i.uris.length > 0, tu: () => D.verknuepfe(i.uris, i.blick.uri) },
            { id: "einverknuepfen", nerd: true, name: "Kopiertes als Verknüpfung einfügen", zeichen: "kabel", tasten: ["Ctrl+Shift+V"], geht: () => i.darf && D.einfuegbar, tu: () => D.verknuepfe(D.ausAblage(), i.blick.uri) },
            { id: "kopierenach", nerd: true, name: "Kopieren nach …", zeichen: "kopieren", tasten: [], geht: () => i.uris.length > 0, tu: () => i.nachPfad("kopieren") },
            { id: "schiebenach", nerd: true, name: "Verschieben nach …", zeichen: "rechts", tasten: [], geht: () => i.uris.length > 0 && i.aendern, tu: () => i.nachPfad("verschieben") },
            { id: "doppelte", nerd: true, name: "Doppelte Dateien suchen", zeichen: "kopieren", tasten: [], geht: () => i.blick.uri.startsWith("file:"), tu: () => i.blick.findeDoppelte() },
            { id: "spalten", nerd: true, name: "Übergeordnete Ordner als Spalten", zeichen: "tabelle", tasten: ["Ctrl+4"], tu: () => D.setze("elternspalten", !w.elternspalten) },
            { id: "zeile", nerd: true, name: "Befehlszeile", zeichen: "code", tasten: ["Ctrl+."], tu: () => i.befehlszeile() },
            { id: "terminal", nerd: true, name: "Terminal hier öffnen", zeichen: "code", tasten: ["Shift+F4"], geht: () => i.blick.uri.startsWith("file:"), tu: () => D.terminal(i.blick.uri) },
            { id: "server", nerd: true, name: "Mit Server verbinden", zeichen: "welt", tasten: ["Ctrl+K"], tu: () => i.verbinde() },
            { id: "gitja", nerd: true, name: "Git: diesem Ordner vertrauen", zeichen: "schild", tasten: [], geht: () => i.blick.gitfremd !== "", tu: () => i.frageGit() },
            { id: "gitnein", nerd: true, name: "Git: diesem Ordner nicht mehr vertrauen", zeichen: "schild", tasten: [], geht: () => i.blick.zweig !== "", tu: () => D.vertraueGit(i.blick, false) },
            { id: "verwalter", nerd: true, name: "Mit Verwaltungsrechten öffnen", zeichen: "schild", tasten: [], geht: () => i.blick.uri.startsWith("file:"), tu: () => D.alsVerwalter(i.blick.uri) }
        ].concat(JSON.parse(aktionen).map((a, n) => ({ id: "eigene:" + a.name, nerd: true, name: a.name, zeichen: "blitz", tasten: [], geht: () => passt(a), tu: () => D.fuehreAus(a, i.uris, i.blick.uri) })));
    }
    readonly property var gueltig: alle.filter(x => w.bastler || !x.nerd)
    function passt(a) {
        const g = i.gewaehlt;
        if (a.fuer === "ordner") return g.length > 0 && g.every(x => x.ordner);
        if (a.fuer === "dateien") return g.length > 0 && !g.some(x => x.ordner);
        if (a.fuer === "bilder") return g.length > 0 && g.every(x => x.gruppe === "bild");
        return true;
    }
    function tastenVon(x) { const e = w.tasten[x.id]; return e === undefined ? x.tasten.concat(x.laie && !w.bastler ? x.laie : []) : e ? [e] : []; }
    function taste(id) { const x = alle.find(y => y.id === id), t = x ? tastenVon(x) : []; return t.length ? deutsch(t[0]) : ""; }
    function deutsch(t) {
        return t.replace(/\bLeft\b/, "←").replace(/\bRight\b/, "→").replace(/\bUp\b/, "↑").replace(/\bDown\b/, "↓").replace("Ctrl", "Strg").replace("Shift", "Umschalt").replace("PgDown", "Bild ab").replace("PgUp", "Bild auf").replace("Home", "Pos1").replace("End", "Ende").replace("Del", "Entf").replace("Backspace", "Rücktaste");
    }
    function geht(x) { return !x.geht || x.geht(); }
    function tu(id) { const x = gueltig.find(y => y.id === id); if (x && geht(x)) x.tu(); }
    function menue(id) { const x = alle.find(y => y.id === id); return { name: x.name, zeichen: x.zeichen, taste: taste(id), aus: !geht(x), tu: x.tu }; }

    readonly property var optionen: [
        { seite: "Ansicht", liste: [
            { k: "endungen", name: "Dateiendungen zeigen", hilfe: "Zum Beispiel „.jpg“ hinter dem Namen", art: "schalter" },
            { k: "versteckte", name: "Versteckte Dateien zeigen", art: "schalter" },
            { k: "ordnerzuerst", name: "Ordner vor Dateien", art: "schalter" },
            { k: "vorschaubilder", name: "Vorschaubilder", hilfe: "Aus spart Rechenzeit bei sehr vielen Bildern", art: "schalter" },
            { k: "dichte", name: "Zeilenabstand der Liste", art: "wahl", werte: [["eng", "Eng"], ["normal", "Normal"], ["weit", "Weit"]] },
            { k: "spalten", name: "Spalten der Liste", art: "mehrere", werte: [["zeit", "Geändert"], ["erstellt", "Erstellt"], ["typ", "Art"], ["endung", "Endung"], ["umfang", "Größe"], ["rechte", "Rechte"], ["besitzer", "Besitzer"], ["etikett", "Etikett"]] },
            { k: "ordnergroessen", name: "Größe von Ordnern ausrechnen", hilfe: "Dauert bei großen Ordnern etwas", art: "schalter" },
            { k: "zeitgenau", name: "Datum mit Sekunden", art: "schalter" },
            { k: "binaer", name: "Größen in KiB und MiB", hilfe: "Zählt mit 1024 statt 1000", art: "schalter" },
            { k: "grundstaerke", name: "Hintergrundbild im Fenster", hilfe: "Wie stark das Bild des Schreibtischs durchscheint", art: "regler", von: 0, bis: 60 }] },
        { seite: "Bedienung", liste: [
            { k: "einklick", name: "Mit einem Klick öffnen", hilfe: "Markieren geht dann mit Strg oder mit einem Rahmen", art: "schalter" },
            { k: "loeschfrage", name: "Vor dem Papierkorb nachfragen", art: "schalter" },
            { k: "jeordner", name: "Ansicht für jeden Ordner einzeln merken", art: "schalter" },
            { k: "wiederoeffnen", name: "Beim Start die letzten Reiter öffnen", art: "schalter" },
            { k: "startort", name: "Neue Fenster beginnen bei", art: "ort" }] },
        { seite: "Werkzeuge", liste: [
            { k: "bastler", name: "Werkzeuge für Experten", hilfe: "Geteiltes Fenster, Befehlspalette, Umbenennen mit Mustern, Rechte, Etiketten, doppelte Dateien und mehr. Der Schalter gilt für ganz Rastona, auch für die Einstellungen.", art: "schalter" },
            { k: "elternspalten", nerd: true, name: "Übergeordnete Ordner als Spalten", art: "schalter" },
            { k: "befehlszeile", nerd: true, name: "Befehlszeile unter den Dateien", art: "schalter" },
            { k: "git", nerd: true, name: "Stand von Git anzeigen", hilfe: "Zeigt Zweig und geänderte Dateien. Jedem Ordner musst du einmal zustimmen, denn git kann darin hinterlegte Befehle starten", art: "schalter" },
            { k: "terminal", nerd: true, name: "Terminal", art: "programm", werte: [["", "Automatisch"]].concat(D.terminals) }] }
    ]
}
