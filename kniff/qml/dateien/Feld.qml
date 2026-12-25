import QtQuick
import QtQuick.Controls.Basic

TextField {
    id: f
    property int rand: 1
    color: F.text
    placeholderTextColor: F.neben
    selectionColor: F.akzent
    selectedTextColor: F.akzenttext
    font.family: F.d.schrift
    font.pixelSize: 13
    leftPadding: 12; rightPadding: 12; topPadding: 0; bottomPadding: 0
    implicitHeight: 34
    verticalAlignment: TextInput.AlignVCenter
    selectByMouse: true
    background: Rectangle {
        radius: F.klein; color: F.karte
        border.width: f.activeFocus ? 2 : 1; border.color: f.activeFocus ? F.akzent : F.linie
    }
}
