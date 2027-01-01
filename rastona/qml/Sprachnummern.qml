import QtQuick
import QtQuick.Window

// Eine Nummer an allem, was sich anklicken lässt. Das Fenster besteht nur aus den Schildern (sprachdienst.py schneidet es zu),
// damit man auch ohne Durchsichtigkeit sieht, was darunter liegt.
Window {
    id: fenster
    readonly property var s: JSON.parse(Sprache.stand)
    title: "Rastona-Nummern"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    color: "transparent"
    Repeater {
        model: fenster.s.marken
        Rectangle {
            id: schild
            required property var modelData
            required property int index
            x: modelData.x; y: modelData.y; width: modelData.b; height: modelData.h
            color: "#101418"
            border { width: 1; color: "#ffd257" }
            Schrift { anchors.centerIn: parent; text: schild.index + 1; color: "#ffd257"; font.pixelSize: schild.height * .68; font.weight: Font.Bold }
        }
    }
}
