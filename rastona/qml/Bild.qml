import QtQuick

// Symbol eines Programms (source) oder eigenes Strichzeichen (zeichen).
Image {
    id: bild
    property string symbol: ""
    property string zeichen: ""
    property color farbe: Thema.text
    property real strich: 1.7
    function hex(c) { return String(c).slice(-6); }
    source: zeichen !== "" ? "image://rastona/zeichen/" + zeichen + "/" + hex(farbe) + "/" + strich
          : symbol !== "" ? (K.bildstand, K.bild(symbol)) : ""
    sourceSize: Qt.size(Math.round(width), Math.round(height))
    fillMode: Image.PreserveAspectFit
    smooth: true
}
