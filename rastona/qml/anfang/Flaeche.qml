import QtQuick
import ".."

// Ruhige Fläche, auf der etwas liegt.
Rectangle {
    radius: Thema.karte
    color: Qt.alpha(Thema.text, .055)
    border.width: 1
    border.color: Thema.kante
}
