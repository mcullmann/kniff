import QtQuick
import QtQuick.Layouts

// Die Ordner, die der KI-Helfer benutzen darf. Hinzufügen über den Dialog oder mit einem Klick auf einen Vorschlag.
ColumnLayout {
    id: feld
    property bool klappe: false         // in der Klappe, die sich für den Dialog schließen muss
    property bool noetig: false         // ohne Ordner geht es nicht weiter
    readonly property var s: Ki.stand
    spacing: 4
    Repeater {
        model: feld.s.ordner
        RowLayout {
            id: zeile
            required property var modelData
            Layout.fillWidth: true
            spacing: 8
            Bild { Layout.preferredWidth: 18; Layout.preferredHeight: 18; zeichen: "ordner" }
            ColumnLayout {
                spacing: 0
                Schrift { Layout.fillWidth: true; elide: Text.ElideMiddle; textFormat: Text.PlainText; text: zeile.modelData.name }
                Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText; font.pixelSize: 13; color: Thema.neben; text: zeile.modelData.fehler }
            }
            Umschalter {
                text: "darf ändern"
                checked: !zeile.modelData.nurlesen
                Accessible.name: "Die KI darf in " + zeile.modelData.name + " etwas ändern"
                onToggled: Ki.nurLesen(zeile.modelData.id, !checked)
            }
            Bildknopf { bild: "zu"; groesse: 15; padding: 8; text: zeile.modelData.name + " nicht mehr erlauben"; onClicked: Ki.ordner(zeile.modelData.id, false) }
        }
    }
    Schrift { visible: feld.s.ordner.length === 0; Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Thema.neben; text: "Noch kein Ordner dabei." }
    Flow {
        Layout.fillWidth: true
        Layout.topMargin: 4
        spacing: 6
        Knopf { text: "Ordner hinzufügen"; bild: "plus"; betont: feld.noetig && !feld.s.bereit; onClicked: Ki.waehleOrdner(feld.klappe) }
        Repeater {
            model: feld.s.vorschlaege
            Knopf { required property var modelData; text: "+ " + modelData.name; Accessible.name: modelData.name + " hinzufügen"; onClicked: Ki.ordner(modelData.id, true) }
        }
    }
}
