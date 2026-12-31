import QtQuick
import QtQuick.Window

// Klicken durch Stillhalten: am Rand die Wahl des nächsten Klicks, um die Maus ein Ring, der sich füllt.
Window {
    id: w
    title: "Rastona-Klickwahl"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    width: 92; height: spalte.height + 12
    readonly property var f: D.farben
    readonly property var s: D.stand
    property Window ring: Window {
        title: "Rastona-Klickring"
        flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
        color: "transparent"
        width: 64; height: 64
        x: w.s.x - 32; y: w.s.y - 32
        visible: w.s.teil > 0
        Canvas {
            anchors.fill: parent
            readonly property real teil: w.s.teil
            onTeilChanged: requestPaint()
            onPaint: {
                const c = getContext("2d");
                c.reset();
                for (const [breite, farbe, bis] of [[9, "rgba(0,0,0,0.75)", 1], [5, "rgba(255,255,255,0.9)", 1], [5, String(w.f.akzent), teil]]) {
                    c.beginPath();
                    c.lineWidth = breite;
                    c.strokeStyle = farbe;
                    c.arc(32, 32, 25, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * bis);
                    c.stroke();
                }
            }
        }
    }
    Rectangle { anchors.fill: parent; radius: 10; color: w.f.grund; border { width: 1; color: w.f.neben } }
    Column {
        id: spalte
        x: 6; y: 6
        width: parent.width - 12
        spacing: 4
        Repeater {
            model: JSON.parse(D.arten)
            Rectangle {
                id: feld
                required property var modelData
                readonly property bool an: w.s.art === modelData.id
                width: spalte.width; height: 62
                radius: 7
                color: an ? w.f.akzent : maus.containsMouse ? w.f.feld : "transparent"
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.name
                Accessible.checked: an
                Klickbild { anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 7 } art: feld.modelData.zeichen; farbe: schrift.color }
                Text {
                    textFormat: Text.PlainText
                    id: schrift
                    anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 6 }
                    text: feld.modelData.id === "ziehen" && w.s.haelt ? "Loslassen" : feld.modelData.name
                    color: feld.an ? w.f.akzenttext : w.f.text
                    font { pixelSize: 12; family: w.f.schrift }
                }
                MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; onClicked: D.waehle(feld.modelData.id) }
            }
        }
    }
}
