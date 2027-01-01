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
    property bool weich: false          // ändert ihre Größe fließend; der Inhalt nimmt dann innen als Maß
    property bool haelt: false          // ein Menü über der Klappe ist offen: Sie bleibt, obwohl sie gerade nicht vorn ist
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
    // Wer fließend wächst, hat von Anfang an ein Fenster mit genug Platz dafür: Beim Vergrößern und Versetzen eines Fensters sähe man
    // sonst kurz den Inhalt an der alten Stelle. Klicks neben der Fläche gehen durch (Widgets.klickbar).
    readonly property rect raum: {
        const i = innen, f = lage.frei, b = Math.max(i.width, Math.min(1120, f.width - 2 * abstand));
        if (!weich || ort || !quer) return i;
        return Qt.rect(Math.max(f.x, Math.min(i.x + i.width - b, f.x + f.width - b)), lage.seite === "oben" ? i.y : f.y, b, lage.seite === "oben" ? f.y + f.height - i.y : i.y + i.height - f.y);
    }
    readonly property rect tastbar: weich ? Qt.rect(innen.x - soll.x, innen.y - soll.y, innen.width, innen.height) : Qt.rect(0, 0, soll.width, soll.height)
    onTastbarChanged: melde()
    onVisibleChanged: if (visible) melde()
    property bool geformt: false
    function melde() {
        if (!visible || !weich && !geformt) return;
        geformt = weich;
        Widgets.klickbar(fenster, tastbar.x, tastbar.y, tastbar.width, tastbar.height);
    }
    readonly property rect soll: {
        return Qt.rect(raum.x - luft("l"), raum.y - luft("o"), raum.width + luft("l") + luft("r"), raum.height + luft("o") + luft("u"));
    }
    Gleiter { id: gleiter; ziel: fenster.innen; an: fenster.weich && fenster.visible && eingewoehnt.fertig }
    Timer { id: eingewoehnt; property bool fertig: false; interval: 300; running: fenster.visible; onTriggered: fertig = true }
    function richte() {
        if (x !== soll.x || y !== soll.y || width !== soll.width || height !== soll.height) Widgets.setzeOrt(fenster, soll.x, soll.y, soll.width, soll.height);
    }
    onSollChanged: { richte(); nachher.restart(); }
    onWidthChanged: nachher.restart()
    onHeightChanged: nachher.restart()
    onAufChanged: {
        warAktiv = false;
        eingewoehnt.fertig = false;
        richte();
        visible = auf;
        nachher.restart();
    }
    Timer { id: nachher; interval: 40; onTriggered: fenster.richte() }
    onActiveChanged: {
        if (active) {
            warAktiv = true;
        } else if (warAktiv && auf && !haelt) {
            weg();
        }
    }
    Kasten {
        id: kasten
        x: gleiter.ist.x - fenster.soll.x; y: gleiter.ist.y - fenster.soll.y
        width: gleiter.ist.width; height: gleiter.ist.height
        mass: Qt.size(fenster.innen.width, fenster.innen.height)
        fest: fenster.fest
        ecke: fenster.fest && Thema.guss ? 0 : Thema.radius
        ort: Qt.point(fenster.innen.x - fenster.lage.schirm.x, fenster.innen.y - fenster.lage.schirm.y)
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
