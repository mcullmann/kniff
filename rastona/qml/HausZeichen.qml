import QtQuick

// Zeichen aus Home Assistant („mdi:robot-vacuum“). Rastona holt sie von dort, der Stand zählt mit, wenn neue da sind.
Image {
    property string name: ""
    property color farbe: Thema.text
    source: name !== "" ? "image://rastona/mdi/" + name + "/" + String(farbe).slice(-6) + "/" + Haus.zeichenstand : ""
    sourceSize: Qt.size(Math.round(width), Math.round(height))
    smooth: true
}
