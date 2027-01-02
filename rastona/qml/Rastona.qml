import QtQuick
import QtQuick.Window
import QtQml
import "Lage.js" as Lage

// Alle Fenster der Oberfläche. Python richtet sie anhand ihres objectName ein (shell.py).
QtObject {
    id: alles
    readonly property var lage: K.lage
    // Dieselbe Lage ohne den Platz, den Bildschirmtastatur und Lupe belegen: Wer dort tippt, muss alle Tasten sehen.
    function neben(l) {
        const r = Hilfen.rand, f = l.frei;
        if (r.x !== l.schirm.x || r.y !== l.schirm.y) return l;
        const y = Math.max(f.y, l.schirm.y + r.oben), u = Math.min(f.y + f.height, l.schirm.y + l.schirm.height - r.unten);
        return u - y < 200 ? l : Object.assign({}, l, { frei: { x: f.x, y: y, width: f.width, height: u - y } });
    }

    readonly property Window grund: Schreibtisch { objectName: "grund" }
    // Je Leiste ein Fenster: auf mehreren Bildschirmen und für die zweite, schmale Leiste
    // Eine Liste statt einer Zahl als Modell: Kommt eine Leiste dazu, bleiben die übrigen Fenster bestehen.
    readonly property ListModel leistenliste: ListModel {}
    readonly property int leistenzahl: K.leistenzahl
    onLeistenzahlChanged: {
        while (leistenliste.count < leistenzahl) leistenliste.append({});
        while (leistenliste.count > leistenzahl) leistenliste.remove(leistenliste.count - 1);
    }
    readonly property Instantiator leisten: Instantiator {
        model: alles.leistenliste
        onObjectAdded: (nr, fenster) => K.leisteDa(nr, fenster)
        onObjectRemoved: nr => K.leisteWeg(nr)
        delegate: Window {
            id: rahmen
            required property int index
            readonly property var lage: K.leisten[index] || K.leisten[0]
            readonly property alias inhalt: leiste
            readonly property alias drauf: drauf.hovered
            title: "Rastona-Leiste"
            flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
            color: "transparent"
            Item {
                id: bereich
                anchors.fill: parent
                opacity: 0
                NumberAnimation on opacity { id: ankunft; running: false; to: 1; duration: 3 * Thema.dauer; easing.type: Easing.InOutQuad }
                Connections { target: rahmen; enabled: !ankunft.running && bereich.opacity === 0; function onFrameSwapped() { ankunft.start(); } }
                HoverHandler { id: drauf }      // außerhalb der Leiste, weil sie sich verstecken und dabei wegfahren kann
                Leiste { id: leiste; anchors.fill: parent; lage: rahmen.lage; vorschau: alles.vorschau; still: alles.anfang.visible || alles.rundgang.visible; drauf: drauf.hovered }
            }
        }
    }
    // Eine Klappe öffnet sich dort, wo ihr Knopf ist. Gibt es ihn mehrmals, entscheidet die Maus, sonst der Hauptbildschirm.
    property int klappennr: -1
    readonly property var klappenlage: K.leisten[klappennr] || K.lage
    property var anker: null
    function finde(modus) {
        const f = [];
        for (let i = 0; i < leisten.count; i++) if (leisten.objectAt(i)) f.push(leisten.objectAt(i));
        const wert = r => (r.inhalt.anker(modus) ? 4 : 0) + (r.drauf ? 2 : 0) + (r.lage.schirmnr === K.lage.schirmnr && r.lage.teil === "haupt" ? 1 : 0);
        return f.reduce((a, b) => !a || wert(b) > wert(a) ? b : a, null);
    }
    function richteKlappe() {
        const r = K.modus === "" ? null : finde(K.modus);
        if (!r) return;
        anker = r.inhalt.anker(K.modus);
        klappennr = r.lage.nr;
    }
    readonly property Window vorschau: Vorschau { objectName: "vorschau" }
    readonly property Window klappe: Klappe { objectName: "klappe"; menue: alles.menue; lage: alles.neben(alles.klappenlage); anker: alles.anker }
    readonly property Window start: Startmenue { objectName: "start"; lage: alles.neben(alles.klappenlage); anker: alles.anker }
    readonly property Window menue: Menue { objectName: "menue"; lage: alles.lage; knopf: modus => { const r = alles.finde(modus); return r && r.inhalt.anker(modus); } }
    readonly property Window hilfe: Tastenhilfe { objectName: "hilfe"; lage: alles.lage }
    readonly property Window meldungen: Meldungen { objectName: "meldungen"; lage: alles.neben(alles.lage); klappe: alles.klappe; menue: alles.menue; neues: alles.neues }
    readonly property Window neues: NeuesKarte { objectName: "neues"; lage: alles.neben(alles.lage); frei: !alles.anfang.visible && !alles.rundgang.visible && !alles.einstellungen.visible && !alles.menue.visible }
    readonly property Window einblendung: Einblendung { objectName: "einblendung"; lage: alles.neben(alles.lage) }
    readonly property Window kante: Window {
        objectName: "kante"
        flags: Qt.FramelessWindowHint | Qt.BypassWindowManagerHint | Qt.WindowTransparentForInput
        color: "transparent"
        Rectangle {
            anchors.fill: parent
            anchors.margins: 6
            radius: 12
            color: Qt.alpha(Thema.akzent, .28)
            border.width: 2
            border.color: Thema.akzent
        }
    }
    readonly property Window platzwahl: Platzwahl { objectName: "platzwahl" }
    readonly property Instantiator widgets: Instantiator {
        model: Widgets.davor
        onObjectAdded: (nr, fenster) => Widgets.fensterDa(fenster.kennung, fenster)
        onObjectRemoved: (nr, fenster) => Widgets.fensterWeg(fenster.kennung)
        delegate: WidgetFenster { stapel: alles.randstapel[kennung] || null }
    }
    // Was am selben Rand angedockt ist, überdeckt sich nicht.
    readonly property var randstapel: {
        const alle = [], oben = [];
        for (let i = 0; i < widgets.count; i++) {
            const w = widgets.objectAt(i), p = w ? w.platz : null;
            if (p && p.o.ebene === "platz" && !p.zug && p.oben) oben.push({ id: w.kennung, r: p.wunsch, wo: p.o.ecke[0] === "l" ? p.o.dx : 99999 - p.o.dx, f: p.frei });
            else if (p && p.o.ebene === "platz" && !p.zug) alle.push({ id: w.kennung, r: p.wunsch, wo: p.o.ecke[1] === "o" ? p.o.dy : 99999 - p.o.dy, f: p.frei });
        }
        return Object.assign(Lage.stapel(alle, 8), Lage.reihe(oben, 8));
    }
    readonly property Window aufnahme: Aufnahme { objectName: "aufnahme"; lage: alles.lage }
    readonly property Window hausbild: HausVollbild { objectName: "hausbild" }
    readonly property Window fensterwahl: Fensterwahl { objectName: "fensterwahl" }
    readonly property Window einstellungen: Einstellungen { objectName: "einstellungen" }
    readonly property Window rundgang: Rundgang { objectName: "rundgang" }
    readonly property Window anfang: ErsteSchritte { objectName: "anfang" }
    readonly property Window uebungsfenster: Uebungsfenster { objectName: "uebungsfenster" }
    // Was die „Ersten Schritte“ gerade erklären, bekommt einen leuchtenden Rahmen. Fehlt es in diesem Skin, bleibt er weg.
    readonly property Fingerzeig fingerzeig: Fingerzeig {
        ort: {
            const was = Anfang.zeigtAuf, l = K.lage;
            if (was === "") return null;
            if (was === "leiste") return Qt.rect(l.fenster.x + l.kasten.x, l.fenster.y + l.kasten.y, l.kasten.width, l.kasten.height);
            const r = alles.finde(was);
            return r && r.inhalt.anker(was);
        }
    }
    // Derselbe Rahmen um ein Widget, zu dem „Neu in Rastona“ geführt hat. Er folgt ihm, während die Fläche wächst und rollt.
    property var widgetort: null
    readonly property Timer widgetsuche: Timer { interval: 120; repeat: true; triggeredOnStart: true; running: Neues.rahmen !== ""; onRunningChanged: if (!running) alles.widgetort = null; onTriggered: alles.widgetort = alles.findeWidget(Neues.rahmen) }
    function findeWidget(kennung) {
        for (let i = 0; i < widgets.count; i++) { const w = widgets.objectAt(i); if (w && w.kennung === kennung) return w.soll; }
        const hinten = K.modus === "zeit" && klappe.item && klappe.item.karte, k = hinten ? klappe.item.karte(kennung) : grund.widgets.karte(kennung);
        if (!k) return null;
        const m = hinten ? klappe.mass : 1, p = k.mapToGlobal(0, 0), r = Qt.rect(p.x - 5, p.y - 5, k.width * m + 10, k.height * m + 10);
        if (!hinten) return r;
        const f = klappe.innen, o = Math.max(r.y, f.y), u = Math.min(r.y + r.height, f.y + f.height);        // Was unten herausragt, gehört nicht eingerahmt.
        return u - o < 30 ? null : Qt.rect(r.x, o, r.width, u - o);
    }
    readonly property Fingerzeig neuesRahmen: Fingerzeig { ort: alles.widgetort }
    readonly property Connections verwaltung: Connections { target: Neues; function onVerwalten() { if (K.modus === "zeit" && alles.klappe.item) { alles.klappe.item.aendern = true; alles.klappe.item.liste = true; } } }
    readonly property Instantiator nummern: Instantiator { model: Schirme.liste.filter(s => s.an && !s.gleich); delegate: Schirmnummern {} }
    readonly property Window mikrofon: Mikrofon { objectName: "mikrofon"; lage: alles.lage }
    readonly property Window sprachfeld: Sprachfeld { objectName: "sprachfeld"; lage: alles.lage }
    readonly property Window sprachnummern: Sprachnummern { objectName: "sprachnummern" }
    // Worauf der KI-Helfer gerade zeigt
    property var hinweisort: null
    readonly property Fingerzeig hinweis: Fingerzeig { ort: alles.hinweisort }
    readonly property Timer hinweisuhr: Timer { interval: 8000; onTriggered: alles.hinweisort = null }
    readonly property Connections hinweishorcher: Connections {
        target: Sprache
        function onOrtGezeigt(ort) { alles.hinweisort = Qt.rect(ort.x - 44, ort.y - 32, 88, 64); alles.hinweisuhr.restart(); }
    }
    readonly property Window filmzeichen: Filmzeichen { objectName: "filmzeichen"; lage: alles.lage }
    readonly property Window filmrahmen: Filmrahmen { objectName: "filmrahmen" }
    readonly property Window zeiger: Zeiger { objectName: "zeiger" }
    readonly property Window blitz: Blitz { objectName: "blitz" }
    readonly property Instantiator stapel: Instantiator {
        model: Ideen.reiter
        delegate: Reiter {
            required property var model
            nummer: model.id
            lage: model.lage
            reiter: model.reiter
        }
    }
    readonly property Connections horcher: Connections {
        target: K
        function onOffenGeaendert() { alles.richteKlappe(); }
        // Wer bei offener Klappe die Leiste verstellt, sieht beides gemeinsam wandern.
        function onLageGeaendert() { Qt.callLater(() => { const r = K.modus === "" ? null : alles.leisten.objectAt(alles.klappennr); if (r) alles.anker = r.inhalt.anker(K.modus); else if (K.modus !== "") alles.richteKlappe(); }); }
        function onKanteGezeigt(r) {
            if (r) {
                alles.kante.x = r.x; alles.kante.y = r.y; alles.kante.width = r.width; alles.kante.height = r.height;
            }
            alles.kante.visible = !!r;
        }
    }
}
