import QtQuick

// Verwaltet die Fenster. Das Programm endet mit dem letzten Fenster, sobald auch kein Kopieren mehr läuft.
QtObject {
    id: wurzel
    property var fenster: []
    property Component bauplan: Component { Fenster {} }
    property Connections ruf: Connections {
        target: D
        function onNeuesFenster(uri, weitere) {
            const w = wurzel.bauplan.createObject(null, { ersteOrte: [uri].concat(weitere), versatz: wurzel.fenster.length % 6 });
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
}
