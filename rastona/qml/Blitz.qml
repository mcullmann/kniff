import QtQuick
import QtQuick.Window

// Statt eines Tons: Der Rand des Bildschirms leuchtet einmal auf. Weich und selten, weil hartes Blinken Anfälle auslösen kann.
Window {
    id: fenster
    readonly property int dicke: 26
    title: "Rastona-Blitz"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    color: "transparent"
    x: K.lage.schirm.x; y: K.lage.schirm.y; width: K.lage.schirm.width; height: K.lage.schirm.height
    Connections { target: Hilfen; function onBlitzt() { fenster.visible = true; ablauf.restart(); } }
    Item {
        id: rand
        anchors.fill: parent
        opacity: 0
        Rectangle { anchors.fill: parent; color: "transparent"; border { width: fenster.dicke; color: Thema.akzent } }
        Rectangle { anchors { fill: parent; margins: fenster.dicke } color: "transparent"; border { width: 4; color: "#000000" } }
    }
    SequentialAnimation {
        id: ablauf
        NumberAnimation { target: rand; property: "opacity"; to: 1; duration: 180 }
        PauseAnimation { duration: 450 }
        NumberAnimation { target: rand; property: "opacity"; to: 0; duration: 350 }
        ScriptAction { script: fenster.visible = false }
    }
}
