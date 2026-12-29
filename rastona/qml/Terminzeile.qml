import QtQuick
import QtQuick.Layouts

// Ein Termin mit der Farbe seines Kalenders. Eigene lassen sich entfernen.
RowLayout {
    id: zeile
    required property var t
    property string tag: t.tag          // an welchem Tag mehrtägige Termine gerade stehen
    property bool aenderbar: false
    signal aendern()
    spacing: 9
    HoverHandler { id: maus }
    Rectangle { Layout.fillHeight: true; Layout.minimumHeight: 20; implicitWidth: 4; radius: 2; color: zeile.t.farbe || Thema.akzent }
    ColumnLayout {
        spacing: 0
        Schrift { Layout.fillWidth: true; text: zeile.t.titel; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
        Schrift {
            Layout.fillWidth: true
            elide: Text.ElideRight
            font.pixelSize: 12
            color: Thema.neben
            text: (zeile.t.kalender === "Feiertage" ? "Feiertag" : zeile.t.uhr === "" || zeile.tag !== zeile.t.tag ? "ganzer Tag" : zeile.t.uhr + (zeile.t.ende ? " bis " + zeile.t.ende : "") + " Uhr")
                + ({ woche: "  ·  jede Woche", monat: "  ·  jeden Monat", jahr: "  ·  jedes Jahr" }[zeile.t.wieder] || "")
                + (zeile.t.ort ? "  ·  " + zeile.t.ort.split("\n")[0] : "")
        }
    }
    Bildknopf { visible: zeile.aenderbar && zeile.t.eigen !== ""; opacity: maus.hovered || activeFocus ? 1 : 0; bild: "stift"; groesse: 14; padding: 6; text: "Termin ändern"; onClicked: zeile.aendern() }
    Sicher { visible: zeile.t.eigen !== ""; text: "Termin entfernen"; onJa: Widgets.terminWeg(zeile.t.eigen) }
}
