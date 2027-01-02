import QtQuick
import QtQuick.Layouts
import "../dateien"

// Fortschritt von 0 bis 1; unter 0 läuft er hin und her
Rectangle {
    id: b
    property real anteil: -1
    Layout.fillWidth: true
    implicitHeight: 8; radius: 4; color: Qt.alpha(F.text, .12); clip: true
    Rectangle {
        visible: b.anteil >= 0
        width: b.width * Math.max(b.anteil, .02); height: 8; radius: 4; color: F.akzent
        Behavior on width { NumberAnimation { duration: F.dauer * 1.6; easing.type: Easing.InOutQuad } }
    }
    Rectangle {
        id: l
        visible: b.anteil < 0
        property real lauf: 0
        x: lauf * b.width * .7
        width: b.width * .3; height: 8; radius: 4; color: F.akzent
        SequentialAnimation on lauf {
            running: b.visible && b.anteil < 0; loops: Animation.Infinite
            NumberAnimation { from: 0; to: 1; duration: 900; easing.type: Easing.InOutQuad }
            NumberAnimation { from: 1; to: 0; duration: 900; easing.type: Easing.InOutQuad }
        }
    }
}
