import QtQuick

// Verwaltet die Fenster. Das Programm endet mit dem letzten Fenster, sobald auch kein Kopieren mehr läuft.
QtObject {
    id: wurzel
    property var fenster: []
    property Component bauplan: Component { Fenster {} }
    property Component blattplan: Component { Felderbaum {} }
    // Reiter gehören keinem Fenster, denn sie ziehen um.
    function neuesBlatt(feld) { return wurzel.blattplan.createObject(wurzel, { baum: feld, aktiv: feld }); }
    property Connections ruf: Connections {
        target: D
        function onFensterAusSetup(text) { wurzel.oeffne({ setup: JSON.parse(text) }); }
        function onStandGefragt() {
            const aus = {};
            for (const w of wurzel.fenster) aus[w.nr] = { reiter: w.reiter.map(r => wurzel.stand(r.baum)), aktuell: w.aktuell };
            D.merkeStand(JSON.stringify(aus));
        }
        function onNeuesFenster(uri, weitere) { wurzel.oeffne({ ersteOrte: [uri].concat(weitere), versatz: wurzel.fenster.length % 6 }); }
        function onNeuesFensterMit(b, platz, terminal) { wurzel.oeffne({ mitgebracht: { reiter: [b], platz: platz, terminal: terminal } }); }
    }
    // Was ein Setup sich von einem Reiter merkt. Den Inhalt der Gäste ergänzt die Oberfläche (setups.verschmelze).
    function stand(n) {
        return n.teil ? { teil: n.teil, bei: n.bei, a: stand(n.a), b: stand(n.b) } : n.gast ? { art: "gast", was: n.art, nr: n.nummer, titel: n.titel } : { art: "ordner", uri: n.uri };
    }
    // Ein Terminalfenster will einen Ordner oder den Browser dazu: Hier entsteht das gemeinsame Fenster, an derselben Stelle.
    property Connections mischruf: Connections {
        target: G
        function onMische(terminal, wort, ort, platz) {
            const daneben = wort.startsWith("daneben-"), dazu = wort.replace("daneben-", "");
            wurzel.oeffne({ ersteOrte: dazu === "browser" ? [] : [ort], mitgebracht: { reiter: [], platz: platz, terminal: terminal, dazu: dazu === "browser" ? dazu : "", daneben: daneben } });
        }
        function onMeldung(text, zurueck) { D.meldung(text, zurueck); }
    }
    function oeffne(werte) {
        const w = wurzel.bauplan.createObject(null, Object.assign({ amt: wurzel }, werte));
        wurzel.fenster = wurzel.fenster.concat([w]);
        w.zu.connect(() => {
            wurzel.fenster = wurzel.fenster.filter(x => x !== w);
            D.fensterzahl(wurzel.fenster.length);
            w.destroy(400);
        });
        D.fensterzahl(wurzel.fenster.length);
        w.show();
        w.raise();
        w.requestActivate();
    }
}
