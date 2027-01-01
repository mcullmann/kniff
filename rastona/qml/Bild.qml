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
    // Scharf auch dort, wo Klappen vergrößert erscheinen. Erst wenn die Größe feststeht, sonst rechneten Bild und Anordnung im Kreis.
    property real mass: 1
    Component.onCompleted: mass = Qt.binding(() => visible ? Thema.mass : 1)
    sourceSize: Qt.size(Math.round(width * mass), Math.round(height * mass))
    fillMode: Image.PreserveAspectFit
    smooth: true
}
