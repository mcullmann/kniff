import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

// Zeiten in Hundertstelsekunden; „seit“ ist der Start, „summe“, was vor einer Pause schon gelaufen war.
ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Stoppuhr"
    readonly property var o: karte.o
    readonly property bool laeuft: o.seit > 0
    property real jetzt: Date.now() / 10
    readonly property real zeit: o.summe + (laeuft ? Math.max(0, jetzt - o.seit) : 0)
    readonly property var runden: o.runden.map(r => r.zeit)
    readonly property int beste: runden.length > 1 ? runden.indexOf(Math.min(...runden)) : -1
    function text(h) {
        const s = Math.floor(h / 100);
        return (s >= 3600 ? Math.floor(s / 3600) + ":" + Worte.zwei(Math.floor(s % 3600 / 60)) : Math.floor(s / 60)) + ":" + Worte.zwei(s % 60) + (o.genau ? "," + Math.floor(h % 100 / 10) : "");
    }
    function start() {
        const t = Math.round(Date.now() / 10);
        jetzt = t;
        if (laeuft) { karte.setze("summe", o.summe + t - o.seit); karte.setze("seit", 0); } else karte.setze("seit", t);
    }
    function runde() { const t = Date.now() / 10; jetzt = t; karte.setze("runden", o.runden.concat([{ zeit: Math.max(1, Math.round(o.summe + t - o.seit - runden.reduce((a, b) => a + b, 0))) }])); }
    Timer { interval: feld.o.genau ? 100 : 500; repeat: true; running: feld.laeuft && feld.visible; triggeredOnStart: true; onTriggered: feld.jetzt = Date.now() / 10 }
    spacing: 8
    Schrift { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: feld.text(feld.zeit); font.pixelSize: 44; font.weight: Font.Light }
    RowLayout {
        Layout.alignment: Qt.AlignHCenter
        spacing: 8
        Knopf { betont: true; bild: feld.laeuft ? "pause" : "spiel"; text: feld.laeuft ? "Stopp" : feld.zeit > 0 ? "Weiter" : "Start"; onClicked: feld.start() }
        Knopf { visible: feld.laeuft; bild: "fahne"; text: "Runde"; onClicked: feld.runde() }
        Knopf { visible: !feld.laeuft && feld.zeit > 0; bild: "widerruf"; text: "Auf null"; onClicked: { feld.karte.setze("summe", 0); feld.karte.setze("runden", []); } }
    }
    Repeater {
        model: Math.min(feld.runden.length, feld.o.zeigen)
        RowLayout {
            id: r
            required property int index
            readonly property int nr: feld.runden.length - 1 - index
            Schrift { Layout.fillWidth: true; text: "Runde " + (r.nr + 1); font.pixelSize: 13; color: Thema.neben }
            Schrift { visible: r.nr === feld.beste; text: "schnellste"; font.pixelSize: 13; color: Thema.neben }
            Schrift { text: feld.text(feld.runden[r.nr] || 0); font.pixelSize: 13; font.weight: r.nr === feld.beste ? Font.DemiBold : Font.Normal }
        }
    }
}
