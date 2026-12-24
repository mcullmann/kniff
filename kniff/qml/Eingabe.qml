import QtQuick
import QtQuick.Controls.Basic

TextField {
    color: Thema.text
    placeholderTextColor: Thema.neben
    selectionColor: Thema.akzent
    selectedTextColor: Thema.akzenttext
    font.family: Thema.schriftart
    font.pixelSize: 15
    leftPadding: 12
    rightPadding: 12
    topPadding: 8
    bottomPadding: 8
    background: Rectangle {
        radius: Thema.ecke
        color: Thema.feld
        border.width: parent.activeFocus ? 2 : 1
        border.color: parent.activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .3)
    }
}
