pragma Singleton
import QtQuick

// Farben des Skins für das Fenster von „Dateien“.
QtObject {
    readonly property var d: D.farben
    readonly property bool dunkel: d.dunkel
    readonly property color rahmen: d.rahmen
    readonly property color karte: d.karte
    readonly property color text: d.text
    readonly property color neben: d.neben
    readonly property color linie: d.linie
    readonly property color akzent: d.akzent
    readonly property color akzenttext: d.akzenttext
    readonly property color akzentwort: d.akzentwort
    readonly property color wahl: d.wahl
    readonly property color hauch: d.hauch
    readonly property color druck: d.druck
    readonly property color kartenhauch: d.kartenhauch
    readonly property string ordner: d.ordner
    readonly property int ecke: d.ecke
    readonly property int klein: Math.max(d.ecke - 4, 3)
    readonly property int dauer: Math.round(1.5 * d.tempo)
    function hex(c) { return String(c).slice(-6); }
}
