import QtQuick

// Holt Angaben zu einer Datei nach, sobald die Auswahl kurz stillsteht.
Item {
    id: a
    property string uri: ""
    property bool an: true
    property int warten: 70
    property var d: null
    onUriChanged: { d = null; if (uri && an) uhr.restart(); }
    onAnChanged: if (an && uri && !d) uhr.restart()
    function neu() { if (uri) D.frageNach(uri); }
    Timer { id: uhr; interval: a.warten; onTriggered: a.neu() }
    Connections { target: D; function onAuskunftDa(uri, daten) { if (uri === a.uri) a.d = daten; } }
}
