import QtQuick
import QtQuick.Controls.Basic

// Knopf in Fragen und Dialogen
AbstractButton {
    id: k
    property bool betont: false
    property bool rot: false
    implicitHeight: 34
    implicitWidth: Math.max(76, wort.implicitWidth + 28)
    hoverEnabled: true
    opacity: enabled ? 1 : .4
    Keys.onReturnPressed: clicked()
    Keys.onEnterPressed: clicked()
    background: Rectangle {
        radius: F.klein
        readonly property color ton: k.rot ? "#c42b1c" : F.akzent
        color: k.betont ? Qt.lighter(ton, k.down ? .9 : k.hovered ? 1.1 : 1) : Qt.alpha(F.text, k.down ? .16 : k.hovered ? .11 : .06)
        border.width: k.visualFocus ? 2 : k.betont ? 0 : 1
        border.color: k.visualFocus ? F.text : F.linie
    }
    contentItem: T { id: wort; text: k.text; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; color: k.betont ? (k.rot ? "white" : F.akzenttext) : F.text; font.weight: k.betont ? Font.DemiBold : Font.Normal }
}
