import QtQuick
import QtQuick.Window

// Kurzes Bild in der Mitte bei Lautstärke, Helligkeit und Arbeitsfläche.
Window {
    id: fenster
    required property var lage
    property string was: "ton"
    property int prozent: 0
    property string wort: ""
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    color: "transparent"
    width: 328
    height: 110
    x: lage.frei.x + (lage.frei.width - width) / 2
    y: lage.frei.y + lage.frei.height * .82 - height
    Connections {
        target: K
        function onEinblendung(was, prozent, wort) {
            if (!R.werte["einblendung.an"] && prozent >= 0) return;
            fenster.was = was; fenster.prozent = prozent; fenster.wort = wort;
            fenster.visible = true;
            uhr.restart();
        }
    }
    Ansage { an: fenster.visible; text: fenster.wort }
    Timer { id: uhr; interval: 1300; onTriggered: fenster.visible = false }
    Kasten {
        anchors.fill: parent
        anchors.margins: 24
        Bild {
            x: 18; anchors.verticalCenter: parent.verticalCenter
            width: 26; height: 26
            zeichen: ({ ton: "ton", stumm: "stumm", hell: "sonne", flaeche: "fenster" })[fenster.was] || fenster.was
        }
        Schrift {
            visible: fenster.wort !== ""
            anchors.verticalCenter: parent.verticalCenter
            x: 58
            text: fenster.wort
            font.pixelSize: 16
        }
        Fortschritt {
            visible: fenster.wort === ""
            x: 58; anchors.verticalCenter: parent.verticalCenter
            width: 158
            to: 100
            value: fenster.was === "stumm" ? 0 : fenster.prozent
        }
        Schrift {
            visible: fenster.wort === ""
            anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
            text: fenster.was === "stumm" ? "aus" : fenster.prozent
        }
    }
}
