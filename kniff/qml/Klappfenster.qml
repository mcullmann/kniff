import QtQuick
import QtQuick.Window

// Ein Fenster, das neben der Leiste aufgeht und beim Klick daneben wieder verschwindet.
Window {
    id: fenster
    required property var lage
    property int breite: 400
    property int hoehe: 300
    property string platz: "mitte"      // mitte, anfang, ende (entlang der Leiste)
    property bool auf: false
    property bool warAktiv: false
    signal weg()
    default property alias inhalt: kasten.inhalt
    readonly property alias flaeche: kasten
    readonly property int rand: 24
    readonly property int abstand: 10
    readonly property bool quer: lage.seite === "unten" || lage.seite === "oben"

    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    color: "transparent"
    title: "Kniff"
    // Der Fensterverwalter meldet nach dem Öffnen manchmal noch die alte Größe. Deshalb gilt "soll",
    // und richte() stellt es wieder her.
    readonly property rect soll: {
        const f = lage.frei, b = Math.min(breite, f.width - 20), h = Math.min(hoehe, f.height - 2 * abstand);
        const laengs = (start, ganz, eigen) => platz === "anfang" ? start + abstand : platz === "ende" ? start + ganz - eigen - abstand : start + (ganz - eigen) / 2;
        const x = quer ? laengs(f.x, f.width, b) : lage.seite === "links" ? f.x + abstand : f.x + f.width - b - abstand;
        const y = !quer ? laengs(f.y, f.height, h) : lage.seite === "oben" ? f.y + abstand : f.y + f.height - h - abstand;
        return Qt.rect(Math.round(x) - rand, Math.round(y) - rand, b + 2 * rand, h + 2 * rand);
    }
    function richte() {
        if (x !== soll.x) x = soll.x;
        if (y !== soll.y) y = soll.y;
        if (width !== soll.width) width = soll.width;
        if (height !== soll.height) height = soll.height;
    }
    onSollChanged: { richte(); nachher.restart(); }
    onWidthChanged: nachher.restart()
    onHeightChanged: nachher.restart()
    onAufChanged: {
        warAktiv = false;
        richte();
        visible = auf;
        nachher.restart();
    }
    Timer { id: nachher; interval: 40; onTriggered: fenster.richte() }
    onActiveChanged: {
        if (active) {
            warAktiv = true;
        } else if (warAktiv && auf) {
            weg();
        }
    }
    Kasten {
        id: kasten
        anchors.fill: parent
        anchors.margins: fenster.rand
        opacity: fenster.auf ? 1 : 0
        transform: Translate {
            y: fenster.auf ? 0 : (fenster.lage.seite === "oben" ? -14 : fenster.quer ? 14 : 0)
            Behavior on y { NumberAnimation { duration: Thema.dauer; easing.type: Easing.OutCubic } }
        }
        Behavior on opacity { enabled: fenster.auf; NumberAnimation { duration: Thema.dauer / 2 } }
    }
}
