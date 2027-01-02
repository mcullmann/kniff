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
        color: Qt.alpha(Thema.akzent, zeile.highlighted ? .3 : 0)
        Behavior on color { ColorAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
        Rectangle {     // Maus: eigene Lage, denn zwei Farben ineinander überzublenden blitzt auf
            anchors.fill: parent
            radius: parent.radius
            color: Qt.alpha(Thema.text, zeile.hovered && !zeile.highlighted ? .1 : 0)
            Behavior on color { ColorAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
        }
        border.width: zeile.visualFocus ? 2 : 0
        border.color: Thema.akzent
    }
}
