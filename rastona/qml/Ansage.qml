import QtQuick

// Sagt an, was gerade ausgewählt ist, während der Fokus im Suchfeld bleibt: Das bemerkt ein Vorleseprogramm nicht von selbst.
// Wer schnell weiterblättert, hört nur das Letzte.
Timer {
    property string text: ""
    property bool an: true
    interval: 250
    onTextChanged: if (Hilfen.liestVor && an && text !== "") restart()
    onAnChanged: if (Hilfen.liestVor && an && text !== "") restart()
    onTriggered: if (an) Hilfen.zeige(text)
}
