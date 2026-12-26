import QtQuick
import QtQuick.Controls.Basic

Slider {
    id: r
    implicitHeight: 20; implicitWidth: 120; focusPolicy: Qt.NoFocus
    opacity: enabled ? 1 : .4
    background: Rectangle { y: 8; width: parent.width; height: 4; radius: 2; color: Qt.alpha(F.text, .16); Rectangle { width: r.visualPosition * parent.width; height: 4; radius: 2; color: F.akzent } }
    handle: Rectangle { x: r.visualPosition * (r.width - width); y: 2; width: 16; height: 16; radius: 8; color: F.akzent; border { width: 3; color: F.karte } Schatten { ecke: 8; lagen: 3; tief: 1 } }
}
