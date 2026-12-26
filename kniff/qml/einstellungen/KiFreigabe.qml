import QtQuick
import ".."

// Ordner und Programme für die Stufen „Bestimmte Ordner“ und „Bestimmte Programme“
Column {
    id: seite
    readonly property var s: Ki.stand
    readonly property bool zeigen: s.stufe === "ordner" || s.stufe === "programme"
    spacing: 20
    Karte {
        width: parent.width
        titel: "Diese Ordner darf sie benutzen"
        rand: 16
        KiOrdner { width: parent.width; noetig: seite.s.stufe === "ordner" }
    }
    Karte {
        visible: seite.s.stufe === "programme"
        width: parent.width
        titel: "Diese Programme darf sie bedienen"
        rand: 16
        KiProgramme { width: parent.width }
    }
    Schrift { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; textFormat: Text.PlainText; text: seite.s.meldung }
}
