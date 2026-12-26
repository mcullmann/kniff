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
    readonly property bool quer: lage.seite === "unten" || lage.seite === "oben"
    // Das Fenster liegt ohne Lücke an der Leiste und am Bildschirmrand an; nur eine schwebende Leiste hält Abstand.
    readonly property int abstand: K.skin.leiste.schwebend ? 8 : 0
    // Neben senkrechter Leiste sitzen Startknopf und Uhr unten.
    readonly property string rand: quer ? (platz === "anfang" ? "l" : platz === "ende" ? "r" : "") : platz === "mitte" ? "" : "u"
    readonly property string fest: abstand ? "" : ({ unten: "u", oben: "o", links: "l", rechts: "r" })[lage.seite] + rand
    function luft(seite) { return fest.includes(seite) ? 0 : 24; }     // Platz für den Schatten

    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    color: "transparent"
    title: "Kniff"
    // Der Fensterverwalter meldet nach dem Öffnen manchmal noch die alte Größe. Deshalb gilt "soll",
    // und richte() stellt es wieder her.
    readonly property rect soll: {
        const f = lage.frei, b = Math.min(breite, f.width), h = Math.min(hoehe, f.height);
        const x = rand === "l" || lage.seite === "links" ? f.x + abstand
                : rand === "r" || lage.seite === "rechts" ? f.x + f.width - b - abstand : f.x + (f.width - b) / 2;
        const y = lage.seite === "oben" ? f.y + abstand : quer || rand === "u" ? f.y + f.height - h - abstand : f.y + (f.height - h) / 2;
        return Qt.rect(Math.round(x) - luft("l"), Math.round(y) - luft("o"), b + luft("l") + luft("r"), h + luft("o") + luft("u"));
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
        anchors { leftMargin: fenster.luft("l"); rightMargin: fenster.luft("r"); topMargin: fenster.luft("o"); bottomMargin: fenster.luft("u") }
        fest: fenster.fest
        ecke: fenster.fest && Thema.guss ? 0 : Thema.radius
        ort: Qt.point(fenster.soll.x + fenster.luft("l") - fenster.lage.schirm.x, fenster.soll.y + fenster.luft("o") - fenster.lage.schirm.y)
        opacity: fenster.auf ? 1 : 0
        transform: Translate {
            y: fenster.auf ? 0 : (fenster.lage.seite === "oben" ? -14 : fenster.quer ? 14 : 0)
            Behavior on y { NumberAnimation { duration: Thema.dauer; easing.type: Easing.OutCubic } }
        }
        Behavior on opacity { enabled: fenster.auf; NumberAnimation { duration: Thema.dauer / 2 } }
    }
}
