import QtQuick
import QtQuick.Controls.Basic

ScrollBar {
    id: r
    policy: size < 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
    padding: 2
    minimumSize: .06
    contentItem: Rectangle {
        implicitWidth: r.hovered || r.pressed ? 8 : 5; radius: 4
        color: Qt.alpha(F.text, r.pressed ? .55 : r.hovered ? .42 : .22)
        Behavior on implicitWidth { NumberAnimation { duration: F.dauer / 2; easing.type: Easing.InOutQuad } }
    }
}
