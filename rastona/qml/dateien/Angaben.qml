import QtQuick

// Zweispaltige Liste mit Angaben zu einer Datei
Column {
    id: a
    property var d: null
    property bool alles: false
    property int links: 74
    spacing: 7
    Repeater {
        model: !a.d ? [] : [["Art", a.alles ? a.d.typname || a.d.typ : a.d.typ], ["Größe", a.d.umfang || (a.d.ordner && a.d.pfad[0] === "/" ? "wird gezählt …" : "")], [a.d.ordner ? "Inhalt" : "Maße", a.d.masse],
                             ["Geändert", a.d.zeit], ["Ort", a.alles ? a.d.pfad : a.d.ort], ["War in", a.d.alt], ["Gehört", a.alles ? a.d.besitzer : ""]].filter(x => x[1])
        Row {
            required property var modelData
            T { width: a.links; text: modelData[0]; color: F.neben; font.pixelSize: 12 }
            T { width: a.width - a.links; text: modelData[1]; font.pixelSize: 12; wrapMode: Text.WrapAnywhere; maximumLineCount: 4 }
        }
    }
}
