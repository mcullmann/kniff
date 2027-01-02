import QtQuick
import ".."

// Wie weit schon? Von links nach rechts.
Rectangle {
    id: balken
    property real teil: 0
    property color farbe: Thema.akzent
    implicitHeight: 10
    radius: height / 2
    color: Qt.alpha(Thema.text, .14)
    Rectangle {
        height: parent.height; radius: height / 2
        width: balken.teil <= 0 ? 0 : Math.max(height, parent.width * Math.min(1, balken.teil))
        color: balken.farbe
        Behavior on width { NumberAnimation { duration: Thema.dauer * 3; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
    }
}
