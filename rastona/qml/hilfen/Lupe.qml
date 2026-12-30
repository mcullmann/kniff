import QtQuick
import QtQuick.Window
import Rastona.Hilfen

// Die Lupe: ein Streifen am Rand oder ein kleines Fenster neben der Maus. Bild und Lage kommen aus lupe.py.
Window {
    title: "Rastona-Lupe"
    flags: D.alsStreifen ? Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
                         : Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    color: "#000000"
    Glas { anchors.fill: parent }
    Rectangle {
        color: "transparent"
        border { width: D.alsStreifen ? 0 : 3; color: D.farben.akzent }
        anchors.fill: parent
    }
    Rectangle { visible: D.alsStreifen; anchors.bottom: parent.bottom; width: parent.width; height: 3; color: D.farben.akzent }
}
