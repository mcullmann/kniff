import QtQuick
import QtQuick.Controls.Basic

ScrollView {
    id: feld
    clip: true
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    ScrollBar.vertical: ScrollBar {
        id: balken
        parent: feld
        x: feld.width - width
        height: feld.height
        policy: ScrollBar.AsNeeded
        contentItem: Rectangle {
            implicitWidth: 6
            radius: 3
            color: Qt.alpha(Thema.text, balken.pressed ? .7 : .35)
            opacity: balken.size < 1 ? 1 : 0
        }
    }
}
