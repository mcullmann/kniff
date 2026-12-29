import QtQuick
import QtQuick.Window

// Bildschirm einfrieren und mit der Maus einen Bereich markieren.
Window {
    id: fenster
    required property var lage
    property string zweck: "foto"
    property point a
    property point b
    readonly property rect bereich: Qt.rect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(a.x - b.x), Math.abs(a.y - b.y))
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    color: "black"
    title: "Rastona-Aufnahme"
    x: lage.schirm.x; y: lage.schirm.y
    width: lage.schirm.width; height: lage.schirm.height
    Connections {
        target: K
        function onAufnahme(zweck) {
            fenster.zweck = zweck;
            fenster.a = fenster.b = Qt.point(0, 0);
            bild.source = K.ganz("eigen:foto");
            fenster.showFullScreen();
            K.holeVor("aufnahme");
        }
    }
    function fertig(gilt) {
        visible = false;
        bild.source = "";
        if (gilt) {
            K.ausschnittFertig(zweck, bereich.x, bereich.y, bereich.width, bereich.height);
        }
    }
    Image { id: bild; anchors.fill: parent; cache: false }
    // Vier Schleier rund um den markierten Bereich
    component Schleier: Rectangle { color: "#99000000"; visible: fenster.zweck !== "farbe" }
    Schleier { width: parent.width; height: fenster.bereich.y }
    Schleier { y: fenster.bereich.y + fenster.bereich.height; width: parent.width; height: parent.height - y }
    Schleier { y: fenster.bereich.y; width: fenster.bereich.x; height: fenster.bereich.height }
    Schleier { y: fenster.bereich.y; x: fenster.bereich.x + fenster.bereich.width; width: parent.width - x; height: fenster.bereich.height }
    Rectangle {
        x: fenster.bereich.x - 1; y: fenster.bereich.y - 1
        width: fenster.bereich.width + 2; height: fenster.bereich.height + 2
        color: "transparent"
        border.color: Thema.akzent
        border.width: 2
        visible: fenster.bereich.width > 0 && fenster.zweck !== "farbe"
    }
    Kasten {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 40
        width: satz.implicitWidth + 40; height: 46
        visible: fenster.bereich.width === 0
        Schrift {
            id: satz
            anchors.centerIn: parent
            text: (fenster.zweck === "farbe" ? "Klick auf die Farbe, die du haben willst." : fenster.zweck === "text" ? "Zieh mit der Maus über den Text, den du kopieren willst." : fenster.zweck === "film" ? "Zieh mit der Maus über den Bereich, den du aufnehmen willst." : "Zieh mit der Maus über den Bereich, den du fotografieren willst.") + " Abbrechen mit Esc."
        }
    }
    MouseArea {
        anchors.fill: parent
        focus: true
        cursorShape: Qt.CrossCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        Keys.onEscapePressed: fenster.fertig(false)
        onPressed: e => {
            if (e.button === Qt.RightButton) {
                fenster.fertig(false);
            } else {
                fenster.a = fenster.b = Qt.point(e.x, e.y);
            }
        }
        onPositionChanged: e => { if (fenster.zweck !== "farbe") fenster.b = Qt.point(e.x, e.y); }
        onReleased: if (fenster.visible) fenster.fertig(true)
    }
}
