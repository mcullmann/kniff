import QtQuick
import QtQuick.Layouts

// Eine Zeile zum Auswählen mit Haken, kleinem Nebentext und auf Wunsch einem Knopf zum Entfernen.
Zeile {
    id: zeile
    property string bild: ""
    property string dazu: ""
    property bool gewaehlt: false
    property bool entfernbar: false
    signal entfernen()
    Layout.fillWidth: true
    highlighted: gewaehlt
    contentItem: RowLayout {
        spacing: 9
        Bild { visible: zeile.bild !== ""; Layout.preferredWidth: 18; Layout.preferredHeight: 18; zeichen: zeile.bild }
        ColumnLayout {
            spacing: 0
            Schrift { Layout.fillWidth: true; text: zeile.text; elide: Text.ElideRight }
            Schrift { visible: text !== ""; Layout.fillWidth: true; text: zeile.dazu; elide: Text.ElideMiddle; font.pixelSize: 12; color: Thema.neben }
        }
        Bild { visible: zeile.gewaehlt; Layout.preferredWidth: 16; Layout.preferredHeight: 16; zeichen: "haken" }
        Sicher { visible: zeile.entfernbar; text: "Entfernen"; onJa: zeile.entfernen() }
    }
}
