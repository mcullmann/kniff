import QtQuick
import QtQuick.Window

// Ein Fenster, das neben der Leiste aufgeht und beim Klick daneben wieder verschwindet.
Window {
    id: fenster
    required property var lage
    property int breite: 400
    property int hoehe: 300
    property string platz: "mitte"      // mitte, anfang, ende (entlang der Leiste)
    property var anker: null            // Rechteck des Knopfs, zu dem die Klappe gehört, falls es einen gibt
    property bool auf: false
    property bool warAktiv: false
    signal weg()
    default property alias inhalt: buehne.data
    readonly property alias flaeche: kasten
    readonly property bool quer: lage.seite === "unten" || lage.seite === "oben"
    // Das Fenster liegt ohne Lücke an der Leiste und am Bildschirmrand an; nur eine schwebende Leiste hält Abstand.
    readonly property int abstand: lage.schwebend || ort ? 8 : 0
    property var ort: null              // statt an der Leiste: { frei, maus, x, y }; neben der Maus oder in der Mitte dieses Bildschirms
    // Vergrößert wird nur so weit, dass auf kleinen Bildschirmen nichts abgeschnitten wird. Was ohnehin alles ausfüllt (9999), ordnet sich selbst.
    readonly property real mass: {
        const f = ort ? ort.frei : lage.frei, rand = ort ? 16 : 2 * abstand;
        return Thema.mass <= 1 ? 1 : Math.max(1, Math.min(Thema.mass, breite > 9000 ? 9 : (f.width - rand) / breite, hoehe > 9000 ? 9 : (f.height - rand) / hoehe));
    }
    readonly property int weit: Math.ceil(breite * mass)
    readonly property int hoch: Math.ceil(hoehe * mass)
    readonly property rect innen: {
        if (ort) {
            const f = ort.frei, b = Math.min(weit, f.width - 16), h = Math.min(hoch, f.height - 16);
            const in_ = (w, von, lang, eigen) => Math.round(Math.max(von + 8, Math.min(w, von + lang - eigen - 8)));
            return Qt.rect(in_(ort.maus ? ort.x + 12 : f.x + (f.width - b) / 2, f.x, f.width, b), in_(ort.maus ? ort.y + 12 : f.y + (f.height - h) / 2, f.y, f.height, h), b, h);
        }
        const f = lage.frei, k = lage.kasten, w = lage.fenster, b = Math.min(weit, f.width - 2 * abstand), h = Math.min(hoch, f.height - 2 * abstand);
        const am = platz === "mitte" ? null : anker;
        const x = quer ? stelle(am ? am.x + am.width / 2 : w.x + k.x + k.width / 2, b, f.x, f.width, am) : lage.seite === "links" ? f.x + abstand : f.x + f.width - b - abstand;
        const y = !quer ? stelle(am ? am.y + am.height / 2 : w.y + k.y + k.height / 2, h, f.y, f.height, am) : lage.seite === "oben" ? f.y + abstand : f.y + f.height - h - abstand;
        return Qt.rect(Math.round(x), Math.round(y), b, h);
    }
    // Mitten vor dem Knopf; liegt er nahe am Ende der Kante, schließt die Klappe dort bündig ab.
    function stelle(mitte, lang, von, ganz, am) {
        const nah = lang / 2 + (am ? 40 : 0), ende = von + ganz;
        if (lang + 2 * abstand < ganz && !am && mitte - nah >= von && mitte + nah <= ende) return mitte - lang / 2;
        if (mitte - von <= nah && mitte - von <= ende - mitte) return von + abstand;
        if (ende - mitte <= nah) return ende - lang - abstand;
        return mitte - lang / 2;
    }
    // Wo die Klappe anliegt, bleibt sie gerade.
    readonly property string fest: abstand ? "" : ({ unten: "u", oben: "o", links: "l", rechts: "r" })[lage.seite]
        + (quer ? (innen.x === lage.frei.x ? "l" : "") + (innen.x + innen.width === lage.frei.x + lage.frei.width ? "r" : "")
                : (innen.y === lage.frei.y ? "o" : "") + (innen.y + innen.height === lage.frei.y + lage.frei.height ? "u" : ""))
    function luft(seite) { return fest.includes(seite) ? 0 : 24; }     // Platz für den Schatten

    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    color: "transparent"
    title: "Rastona"
    // Der Fensterverwalter meldet nach dem Öffnen manchmal noch die alte Größe. Deshalb gilt "soll",
    // und richte() stellt es wieder her.
    readonly property rect soll: {
        return Qt.rect(innen.x - luft("l"), innen.y - luft("o"), innen.width + luft("l") + luft("r"), innen.height + luft("o") + luft("u"));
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
        Item {
            id: buehne
            width: Math.min(fenster.breite, parent.width / fenster.mass)
            height: Math.min(fenster.hoehe, parent.height / fenster.mass)
            scale: fenster.mass
            transformOrigin: Item.TopLeft
        }
    }
}
