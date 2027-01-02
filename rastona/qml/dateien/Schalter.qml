import QtQuick

Rectangle {
    id: s
    property bool an: false
    signal geklickt()
    width: 44; height: 24; radius: 12
    color: an ? F.akzent : Qt.alpha(F.text, .18)
    Behavior on color { ColorAnimation { duration: F.dauer / 2; easing.type: Easing.InOutQuad } }
    Accessible.role: Accessible.CheckBox
    Accessible.checked: an
    Rectangle { x: s.an ? 23 : 3; y: 3; width: 18; height: 18; radius: 9; color: s.an ? F.akzenttext : "white"; Behavior on x { NumberAnimation { duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } } }
    MouseArea { anchors.fill: parent; onClicked: s.geklickt() }
}
