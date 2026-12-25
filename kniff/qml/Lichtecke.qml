import QtQuick
import QtQuick.Shapes

// Weicher Lichtschein, dessen Mittelpunkt genau bei x und y liegt, etwa in einer Bildschirmecke.
Shape {
    id: licht
    property color farbe: Thema.akzent
    property real weite: 90
    ShapePath {
        strokeWidth: -1
        fillGradient: RadialGradient {
            centerX: 0; centerY: 0
            focalX: 0; focalY: 0
            centerRadius: licht.weite
            GradientStop { position: 0; color: Qt.alpha(licht.farbe, .75) }
            GradientStop { position: .4; color: Qt.alpha(licht.farbe, .3) }
            GradientStop { position: 1; color: Qt.alpha(licht.farbe, 0) }
        }
        startX: -licht.weite; startY: -licht.weite
        PathLine { x: licht.weite; y: -licht.weite }
        PathLine { x: licht.weite; y: licht.weite }
        PathLine { x: -licht.weite; y: licht.weite }
    }
}
