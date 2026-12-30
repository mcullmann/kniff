import QtQuick
import ".."

// Ruhige Fläche, auf der etwas liegt.
Rectangle {
    radius: Math.max(10, Thema.ecke)
    color: Qt.alpha(Thema.text, .055)
    border.width: 1
    border.color: Qt.alpha(Thema.text, .09)
}
