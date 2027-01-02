import QtQuick

Rectangle {
    property real to: 1
    property real value: 0
    implicitHeight: 6
    radius: 3
    color: Qt.alpha(Thema.text, .2)
    Rectangle {
        width: parent.width * Math.max(0, Math.min(1, parent.value / parent.to))
        height: parent.height
        radius: 4
        color: Thema.akzent
        Behavior on width { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
    }
}
