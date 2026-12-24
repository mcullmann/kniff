import QtQuick
import QtQuick.Controls.Basic

ItemDelegate {
    id: zeile
    padding: 8
    leftPadding: 10
    Accessible.name: text
    contentItem: Schrift { text: zeile.text; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter }
    background: Rectangle {
        radius: Thema.ecke
        color: zeile.highlighted ? Qt.alpha(Thema.akzent, .3) : Qt.alpha(Thema.text, zeile.hovered ? .1 : 0)
        border.width: zeile.visualFocus ? 2 : 0
        border.color: Thema.akzent
    }
}
