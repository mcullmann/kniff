import QtQuick
import QtQuick.Window

// Zieht jemand ein Fenster nach oben, stehen hier die Aufteilungen zur Wahl. Losgelassen wird das Fenster auf einem Feld.
// Die Maus gehört solange dem Fensterverwalter; welches Feld getroffen ist, sagt Rastona.
Window {
    id: fenster
    property var karten: []
    property int karte: -1
    property int feld: -1
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
    title: "Rastona-Platzwahl"
    color: "transparent"
    Connections {
        target: K
        function onPlatzwahlGezeigt(text) {
            if (text === "") { fenster.visible = false; return; }
            const d = JSON.parse(text);
            fenster.karten = d.karten;
            fenster.karte = fenster.feld = -1;
            fenster.x = d.lage.x - 24; fenster.y = d.lage.y - 24; fenster.width = d.lage.width + 48; fenster.height = d.lage.height + 48;
            fenster.visible = true;
            fenster.raise();
        }
        function onPlatzGetroffen(karte, feld) {
            fenster.karte = karte; fenster.feld = feld;
            if (fenster.visible) fenster.raise();       // liegt sonst unter der Vorschau
        }
    }
    Kasten {
        anchors.fill: parent
        anchors.margins: 24
        Repeater {
            model: fenster.karten
            Item {
                id: karte
                required property var modelData
                required property int index
                Repeater {
                    model: karte.modelData
                    Rectangle {
                        required property var modelData
                        required property int index
                        readonly property bool an: fenster.karte === karte.index && fenster.feld === index
                        x: modelData.x + 2; y: modelData.y + 2
                        width: modelData.width - 4; height: modelData.height - 4
                        radius: 5
                        color: an ? Thema.akzent : Qt.alpha(Thema.text, fenster.karte === karte.index ? .26 : .14)
                        border.color: an ? Thema.akzent : Qt.alpha(Thema.text, .4)
                    }
                }
            }
        }
        Schrift {
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 10 }
            text: "Lass das Fenster auf einem Feld los"
            color: Thema.neben
            font.pixelSize: 13
        }
    }
}
