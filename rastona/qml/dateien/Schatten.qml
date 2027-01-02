import QtQuick

// Weicher Schatten aus wenigen durchscheinenden Lagen; liegt hinter dem Element, das er umgibt.
Item {
    id: schatten
    property int ecke: 8
    property real staerke: 1
    property int tief: 3
    property int lagen: 5
    anchors.fill: parent
    z: -1
    opacity: F.flach ? 0 : 1
    Repeater {
        model: schatten.lagen
        Rectangle {
            required property int index
            anchors.fill: parent
            anchors.margins: -index * 1.6 - .5
            anchors.topMargin: -index * 1.6 - .5 + schatten.tief
            anchors.bottomMargin: -index * 1.6 - .5 - schatten.tief
            radius: schatten.ecke + index * 1.6
            color: Qt.rgba(0, 0, 0, F.d.schatten * schatten.staerke / schatten.lagen)
        }
    }
}
