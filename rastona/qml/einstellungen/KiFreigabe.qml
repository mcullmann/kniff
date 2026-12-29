import QtQuick
import ".."

// Ordner und Programme für die Stufen „Bestimmte Ordner“ und „Bestimmte Programme“
Column {
    id: seite
    readonly property var s: Ki.stand
    readonly property bool zeigen: mitOrdnern || s.erlaubt.length < 5 || s.meldung !== ""
    readonly property bool mitOrdnern: s.stufe === "ordner" || s.stufe === "programme"
    spacing: 20
    Schrift {
        visible: seite.s.erlaubt.length < 5
        width: parent.width
        wrapMode: Text.WordWrap
        text: seite.s.erlaubt.length < 2 ? "Auf diesem Rechner ist die KI nicht erlaubt. Ändern kann das nur, wer ihn verwaltet." : "Auf diesem Rechner ist höchstens „" + seite.s.hoechstens + "“ erlaubt. Wählst du mehr, bleibt die KI aus."
    }
    Karte {
        visible: seite.mitOrdnern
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
