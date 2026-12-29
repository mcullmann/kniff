import QtQuick

// Feine Lichtlinie zwischen zwei Knöpfen, an beiden Enden auslaufend.
Rectangle {
    id: fuge
    property bool liegend: false        // zwischen Knöpfen, die übereinander stehen
    property color farbe: "white"
    property real staerke: .3
    width: liegend ? parent.width : 1
    height: liegend ? 1 : parent.height
    visible: staerke > 0
    gradient: Gradient {
        orientation: fuge.liegend ? Gradient.Horizontal : Gradient.Vertical
        GradientStop { position: 0; color: Qt.alpha(fuge.farbe, fuge.staerke * .5) }
        GradientStop { position: .4; color: Qt.alpha(fuge.farbe, fuge.staerke) }
        GradientStop { position: 1; color: Qt.alpha(fuge.farbe, 0) }
    }
}
