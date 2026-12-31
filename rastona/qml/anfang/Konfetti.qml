import QtQuick
import ".."

// Bunte Schnipsel, einmal und kurz. Wer Bewegung abgeschaltet hat, sieht keine.
Item {
    id: feld
    property bool an: false
    enabled: false
    clip: true
    Repeater {
        model: feld.an && feld.visible && Thema.dauer > 0 ? 70 : 0
        Rectangle {
            id: schnipsel
            required property int index
            readonly property real weg: Math.random()
            x: feld.width * Math.random()
            y: -20
            width: 8 + 6 * weg; height: 6 + 8 * Math.random(); radius: index % 3 ? 2 : width / 2
            color: ["#e4572e", "#f2b134", "#4aa96c", "#4a7fd6", "#b05cc9"][index % 5]
            SequentialAnimation {
                running: true
                PauseAnimation { duration: 900 * Math.random() }
                ParallelAnimation {
                    NumberAnimation { target: schnipsel; property: "y"; to: feld.height + 20; duration: 1900 + 1500 * schnipsel.weg; easing.type: Easing.InQuad }
                    NumberAnimation { target: schnipsel; property: "x"; to: schnipsel.x + 160 * (Math.random() - .5); duration: 3000 }
                    NumberAnimation { target: schnipsel; property: "rotation"; to: 720 * (Math.random() - .5); duration: 3000 }
                }
                PropertyAction { target: schnipsel; property: "visible"; value: false }
            }
        }
    }
}
