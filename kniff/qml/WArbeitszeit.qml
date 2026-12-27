import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Stempeluhr"
    readonly property var o: karte.o
    readonly property int jetzt: Math.floor(karte.zeit.jetzt.getTime() / 1000)
    readonly property int offen: o.seit ? Math.max(0, jetzt - o.seit) : 0
    readonly property int heute: summe(t => t.tag === karte.zeit.heute) + offen
    readonly property string montag: { const d = Worte.ausSchluessel(karte.zeit.heute); d.setDate(d.getDate() - (d.getDay() + 6) % 7); return Worte.schluessel(d); }
    readonly property int woche: summe(t => t.tag >= montag) + offen
    readonly property var aufgaben: { const s = {}; for (const t of o.tage) if (t.tag >= montag && t.was) s[t.was] = (s[t.was] || 0) + t.sekunden; return Object.entries(s).sort((a, b) => b[1] - a[1]); }
    function summe(passt) { return o.tage.filter(passt).reduce((s, t) => s + t.sekunden, 0); }
    function text(s) { return Math.floor(s / 3600) + ":" + Worte.zwei(Math.floor(s % 3600 / 60)) + " Std."; }
    spacing: 8
    RowLayout {
        spacing: 12
        ColumnLayout {
            spacing: 0
            Schrift { text: feld.text(feld.heute); font.pixelSize: 30; font.weight: Font.Light }
            Schrift { Layout.fillWidth: true; font.pixelSize: 12; color: Thema.neben; elide: Text.ElideRight; text: feld.o.seit ? "Da seit " + Qt.formatTime(new Date(feld.o.seit * 1000), "HH:mm") : "heute" }
        }
        Knopf { betont: !feld.o.seit; bild: feld.o.seit ? "pause" : "spiel"; text: feld.o.seit ? "Gehen" : "Kommen"; onClicked: Widgets.stempel(feld.karte.kennung) }
    }
    Eingabe { visible: feld.o.projekte; enabled: !feld.o.seit; opacity: enabled ? 1 : .7; Layout.fillWidth: true; topPadding: 5; bottomPadding: 5; placeholderText: "Woran arbeitest du?"; Component.onCompleted: text = feld.o.was; onEditingFinished: feld.karte.setze("was", text.trim()) }
    RowLayout {
        Schrift { Layout.fillWidth: true; font.pixelSize: 13; text: "Diese Woche" }
        Schrift { font.pixelSize: 13; color: Thema.neben; text: feld.text(feld.woche) + (feld.o.soll ? " von " + feld.o.soll : "") }
    }
    Rectangle {
        visible: feld.o.soll > 0
        Layout.fillWidth: true
        height: 6; radius: 3; color: Qt.alpha(Thema.text, .15)
        Rectangle { height: 6; radius: 3; width: parent.width * Math.min(1, feld.woche / 3600 / Math.max(feld.o.soll, 1)); color: Thema.akzent }
    }
    Repeater {
        model: feld.o.projekte ? feld.aufgaben.slice(0, 6) : []
        RowLayout { required property var modelData; Schrift { Layout.fillWidth: true; text: modelData[0]; font.pixelSize: 13; elide: Text.ElideRight } Schrift { text: feld.text(modelData[1]); font.pixelSize: 13; color: Thema.neben } }
    }
    RowLayout {
        spacing: 2
        Schrift { text: "Vergessen?"; font.pixelSize: 12; color: Thema.neben }
        Knopf { padding: 3; leftPadding: 7; rightPadding: 7; text: "−15"; Accessible.name: "Heute 15 Minuten weniger"; enabled: feld.summe(t => t.tag === feld.karte.zeit.heute) > 0; onClicked: Widgets.bucheNach(feld.karte.kennung, -15) }
        Knopf { padding: 3; leftPadding: 7; rightPadding: 7; text: "+15 Min."; Accessible.name: "Heute 15 Minuten mehr"; onClicked: Widgets.bucheNach(feld.karte.kennung, 15) }
        Item { Layout.fillWidth: true }
        Bildknopf { visible: feld.o.tage.length > 0; bild: "runterladen"; groesse: 15; padding: 5; text: "Alle Stunden als Tabelle speichern"; onClicked: Widgets.zeitenAlsDatei(feld.karte.kennung) }
    }
}
