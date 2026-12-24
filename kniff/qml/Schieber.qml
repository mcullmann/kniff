import QtQuick
import QtQuick.Controls.Basic

Slider {
    id: s
    implicitHeight: 28
    background: Rectangle {
        x: s.leftPadding
        y: s.topPadding + s.availableHeight / 2 - 2
        width: s.availableWidth
        height: 4
        radius: 2
        color: Qt.alpha(Thema.text, .25)
        Rectangle { width: s.visualPosition * parent.width; height: 4; radius: 2; color: Thema.akzent }
    }
    handle: Rectangle {
        x: s.leftPadding + s.visualPosition * (s.availableWidth - width)
        y: s.topPadding + s.availableHeight / 2 - height / 2
        width: 18; height: 18; radius: 9
        color: Thema.akzent
        border.width: s.activeFocus ? 3 : 0
        border.color: Thema.text
        scale: s.pressed ? 1.15 : 1
    }
}
