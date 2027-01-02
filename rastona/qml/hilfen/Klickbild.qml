import QtQuick

// Kleine Maus, die zeigt, welche Taste drückt.
Item {
    id: bild
    property string art: "maus"
    property color farbe: "white"
    width: 34; height: 28
    Item {
        visible: bild.art !== "pause"
        x: 8
        Rectangle { width: 18; height: 28; radius: 9; color: "transparent"; border { width: 2; color: bild.farbe } }
        Rectangle { visible: bild.art !== "ziehen"; x: bild.art === "rechts" ? 9 : 2; y: 2; width: 7; height: 11; radius: 4; color: bild.farbe }
    }
    Text { textFormat: Text.PlainText; visible: text !== ""; x: 27; y: -4; text: ({ doppelt: "2" })[bild.art] || ""; color: bild.farbe; font { pixelSize: 14; bold: true } }
    Text { textFormat: Text.PlainText; visible: bild.art === "ziehen"; anchors.centerIn: parent; text: "↔"; color: bild.farbe; font { pixelSize: 30; bold: true } }
    Row {
        visible: bild.art === "pause"
        anchors.centerIn: parent
        spacing: 6
        Repeater { model: 2; Rectangle { width: 6; height: 22; radius: 2; color: bild.farbe } }
    }
}
