import QtQuick

// Das Tier, das sich ein Schüler ausgesucht hat.
Image {
    property string tier: "fuchs"
    width: 48; height: width
    source: Qt.resolvedUrl("../../daten/tiere/" + (tier || "fuchs") + ".svg")     // sonst sucht Qt vom Ort dessen aus, der es benutzt
    sourceSize: Qt.size(Math.round(width) * 2, Math.round(width) * 2)
    smooth: true
}
