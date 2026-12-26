import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Eigener Befehl"
    readonly property var o: karte.o
    readonly property bool leer: o.befehl === ""
    spacing: 6
    Schrift {
        visible: !feld.karte.einstellen && !feld.leer && feld.o.an
        Layout.fillWidth: true
        textFormat: Text.PlainText
        font.family: feld.o.klein ? "monospace" : Thema.schriftart
        font.pixelSize: feld.o.klein ? 12 : 14
        wrapMode: Text.WrapAnywhere
        maximumLineCount: feld.o.zeilen
        elide: Text.ElideRight
        text: feld.karte.daten.text || (feld.karte.daten.stand ? "(keine Ausgabe)" : "Läuft …")
    }
    // Ein Befehl aus einem geladenen Aufbau läuft erst, wenn jemand ihn gelesen und erlaubt hat.
    ColumnLayout {
        visible: !feld.karte.einstellen && !feld.leer && !feld.o.an
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Dieser Befehl kommt aus einer Datei. Soll er laufen? Er darf alles, was du darfst." }
        Schrift { Layout.fillWidth: true; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText; font.family: "monospace"; font.pixelSize: 12; text: feld.o.befehl }
        Knopf { text: "Erlauben"; onClicked: Widgets.befehlSetzen(feld.karte.kennung, feld.o.befehl) }
    }
    ColumnLayout {
        visible: feld.karte.einstellen || feld.leer
        spacing: 6
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Die Ausgabe erscheint im Widget. Der Befehl läuft nur, solange die Widgets offen sind, und höchstens 20 Sekunden. Schreibe keine Passwörter hinein." }
        Eingabe { id: zeile; Layout.fillWidth: true; font.family: "monospace"; font.pixelSize: 13; placeholderText: "df -h /"; Component.onCompleted: text = feld.o.befehl; onAccepted: feld.nimm() }
        Knopf { text: "Übernehmen"; betont: true; onClicked: feld.nimm() }
    }
    function nimm() { Widgets.befehlSetzen(karte.kennung, zeile.text); karte.einstellen = false; }
}
