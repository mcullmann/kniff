import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Mein Rechner"
    readonly property var r: Widgets.rechner
    readonly property var o: karte.o
    function menge(b) { return b >= 1e6 ? (b / 1e6).toFixed(1).replace(".", ",") + " MB/s" : Math.round(b / 1e3) + " kB/s"; }
    function dauer(s) { return s >= 86400 ? Math.floor(s / 86400) + " T. " + Math.floor(s % 86400 / 3600) + " Std." : Math.floor(s / 3600) + " Std. " + Math.floor(s % 3600 / 60) + " Min."; }
    // Säulen für den Verlauf und die einzelnen Kerne
    component Saeulen: Row {
        id: saeulen
        property var werte: []
        property int plaetze: werte.length
        Layout.fillWidth: true
        height: 36
        spacing: plaetze > 40 ? 1 : 3
        Repeater {
            model: saeulen.werte
            Item {
                required property var modelData
                width: (saeulen.width - (saeulen.plaetze - 1) * saeulen.spacing) / Math.max(saeulen.plaetze, 1); height: 36
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: Math.max(2, 36 * parent.modelData / 100); radius: Math.min(width / 2, 2); color: parent.modelData >= 90 ? "#ff6a3d" : Thema.akzent }
            }
        }
    }
    spacing: 8
    Repeater {
        model: [{ name: "Prozessor", wert: feld.r.last, text: feld.r.last + " %" },
                { name: "Arbeitsspeicher", wert: feld.r.speicher, text: feld.r.speicher + " %" },
                { name: "Festplatte", wert: feld.r.platte, text: feld.r.frei }]
            .concat(feld.o.laufwerke.split(",").map(p => p.trim()).filter(p => feld.r.laufwerke && feld.r.laufwerke[p]).map(p => ({ name: p, wert: feld.r.laufwerke[p].voll, text: feld.r.laufwerke[p].frei })))
        ColumnLayout {
            required property var modelData
            spacing: 4
            RowLayout {
                Schrift { Layout.fillWidth: true; text: modelData.name; font.pixelSize: 13 }
                Schrift { text: modelData.text; font.pixelSize: 13; color: Thema.neben }
            }
            Rectangle {
                Layout.fillWidth: true
                height: 6; radius: 3
                color: Qt.alpha(Thema.text, .15)
                Rectangle { height: 6; radius: 3; width: parent.width * modelData.wert / 100; color: modelData.wert >= 90 ? "#ff6a3d" : Thema.akzent }
            }
        }
    }
    Schrift { visible: feld.o.verlauf; text: "Prozessor in letzter Zeit"; font.pixelSize: 13 }
    Saeulen { visible: feld.o.verlauf; werte: feld.o.verlauf ? Array(Math.max(0, 60 - feld.r.verlauf.length)).fill(0).concat(feld.r.verlauf) : [] }
    Schrift { visible: feld.o.kerne; text: "Kerne"; font.pixelSize: 13 }
    Saeulen { visible: feld.o.kerne; werte: feld.o.kerne && feld.r.kerne ? feld.r.kerne : [] }
    Repeater {
        model: [feld.o.temperatur ? ["Temperatur", feld.r.grad === null || feld.r.grad === undefined ? "kein Fühler" : feld.r.grad + " °C"] : null,
                feld.o.netz && feld.r.netz ? ["Netz", "↓ " + feld.menge(feld.r.netz.rein) + "   ↑ " + feld.menge(feld.r.netz.raus)] : null,
                feld.o.laufzeit && feld.r.laeuft ? ["Läuft seit", feld.dauer(feld.r.laeuft)] : null,
                feld.o.laufzeit && feld.r.mittel ? ["Last (1, 5, 15 Min.)", feld.r.mittel.map(x => x.toFixed(2).replace(".", ",")).join("  ")] : null,
                feld.o.laufzeit && feld.r.mittel ? ["Auslagerung", feld.r.auslagerung + " %"] : null].filter(x => x)
        RowLayout {
            required property var modelData
            Schrift { Layout.fillWidth: true; text: modelData[0]; font.pixelSize: 13 }
            Schrift { text: modelData[1]; font.pixelSize: 13; color: Thema.neben }
        }
    }
    Repeater {
        model: feld.o.prozesse && feld.r.prozesse ? feld.r.prozesse.slice(0, feld.o.prozesse) : []
        RowLayout {
            required property var modelData
            Schrift { Layout.fillWidth: true; text: modelData.name; font.pixelSize: 13; elide: Text.ElideRight; textFormat: Text.PlainText }
            Schrift { text: modelData.last + " %"; font.pixelSize: 13; color: Thema.neben }
            Schrift { text: modelData.mb + " MB"; font.pixelSize: 13; color: Thema.neben; Layout.preferredWidth: 66; horizontalAlignment: Text.AlignRight }
        }
    }
}
