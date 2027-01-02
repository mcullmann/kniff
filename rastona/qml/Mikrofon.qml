import QtQuick
import QtQuick.Window

// Zeigt beim Diktieren, dass Rastona zuhört.
Window {
    required property var lage
    readonly property bool hoert: Ideen.diktat.lage === "hoert"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    color: "transparent"
    width: 348
    height: 110
    x: lage.frei.x + (lage.frei.width - width) / 2
    y: lage.frei.y + lage.frei.height * .82 - height
    visible: hoert || Ideen.diktat.lage === "schreibt"
    Kasten {
        anchors.fill: parent
        anchors.margins: 24
        Rectangle {
            x: 14; anchors.verticalCenter: parent.verticalCenter
            width: 38; height: 38; radius: 19
            color: Thema.akzent
            opacity: hoert ? 1 : .5
            Bild { anchors.centerIn: parent; width: 22; height: 22; zeichen: "mikrofon"; farbe: Thema.akzenttext }
            SequentialAnimation on scale {
                running: hoert && Thema.dauer > 0
                loops: Animation.Infinite
                NumberAnimation { to: 1.14; duration: 500; easing.type: Easing.InOutSine }
                NumberAnimation { to: 1; duration: 500; easing.type: Easing.InOutSine }
            }
        }
        Column {
            x: 66; anchors.verticalCenter: parent.verticalCenter
            Schrift { text: Ideen.diktat.befehl ? hoert ? "Was soll ich tun?" : "Einen Moment …" : hoert ? "Ich höre dir zu …" : "Ich schreibe es auf …"; font.pixelSize: 16 }
            Schrift {
                readonly property var tasten: (Ideen.diktat.befehl ? R.werte["diktat.taste"] === "tippen" && Werk.tasten.sprachsteuerung : Werk.tasten["diktat:tippen"]) || []
                visible: hoert && tasten.length > 0
                text: "Fertig? " + tasten.join(" + ") + " drücken"
                font.pixelSize: 13
                color: Thema.neben
            }
        }
    }
}
