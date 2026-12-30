import QtQuick
import QtQuick.Window

// Leselineal: oben und unten dunkel, um die Maus herum ein heller Streifen.
Window {
    id: w
    title: "Rastona-Leselineal"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    color: "transparent"
    readonly property real halb: D.werte.linealhoehe / 2
    readonly property color dunkel: Qt.rgba(0, 0, 0, D.werte.linealdunkel / 100)
    Rectangle { width: parent.width; height: Math.max(0, D.ort - w.halb); color: w.dunkel }
    Rectangle { y: D.ort + w.halb; width: parent.width; height: Math.max(0, parent.height - y); color: w.dunkel }
    Rectangle { y: D.ort - w.halb - 2; width: parent.width; height: 2; color: D.farben.akzent }
    Rectangle { y: D.ort + w.halb; width: parent.width; height: 2; color: D.farben.akzent }
}
