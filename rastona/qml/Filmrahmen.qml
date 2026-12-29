import QtQuick
import QtQuick.Window

// Zeigt, welcher Teil des Bildschirms aufgenommen wird. Der Strich liegt knapp außerhalb und kommt nicht mit aufs Video.
Window {
    readonly property var r: Film.stand.rahmen
    readonly property int luft: 5
    title: "Rastona-Aufnahmerahmen"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    color: "transparent"
    x: r ? r.x - luft : 0
    y: r ? r.y - luft : 0
    width: r ? r.width + 2 * luft : 1
    height: r ? r.height + 2 * luft : 1
    visible: !!r && Film.stand.lage !== "schreibt"
    Rectangle { anchors.fill: parent; color: "transparent"; border.width: 3; border.color: Film.stand.lage === "laeuft" ? "#e0483d" : Thema.akzent }
}
