import QtQuick

// Strichzeichen
Image {
    property string zeichen: ""
    property color farbe: F.text
    property real strich: 1.7
    width: 18; height: 18
    source: zeichen ? "image://datei/zeichen/" + zeichen + "/" + F.hex(farbe) + "/" + strich : ""
    sourceSize: Qt.size(width, height)
}
