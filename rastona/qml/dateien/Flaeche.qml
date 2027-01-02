import QtQuick
import QtQuick.Controls.Basic

// Die Dateien des Ordners als Kacheln, Liste oder große Bilder. Maus und Tasten gelten für alle drei Arten gleich.
Item {
    id: fl
    property var inhalt
    property var blick
    readonly property string art: blick ? blick.ansicht : D.werte.ansicht
    readonly property bool liste: art === "liste"
    readonly property var sicht: lader.item
    readonly property int groesse: D.werte.groesse
    readonly property int breit: Math.max(1, width - 2 * rand - 10)
    readonly property int rand: 12
    readonly property int kopfhoehe: liste ? 38 : 0
    readonly property int spalten: liste ? 1 : Math.max(1, Math.floor(breit / (art === "galerie" ? 230 : groesse + 40)))
    readonly property real zellbreite: liste ? breit : Math.floor(breit / spalten)
    readonly property int zellhoehe: liste ? ({ eng: 28, weit: 50 }[D.werte.dichte] || 38) : art === "galerie" ? Math.round(zellbreite * .72) + 44 : groesse + 54
    readonly property int trefferbreite: liste ? breit : art === "galerie" ? zellbreite - 14 : Math.min(zellbreite - 6, groesse + 40)
    property int zielzeile: -1                      // Ordner unter einer gezogenen Datei
    property string zielwort: ""
    property int umbenannt: -1
    property string getippt: ""

    // ---- Wo liegt was
    function oben() { return sicht ? sicht.contentY - sicht.originY : 0; }     // schließt den Rand oben mit ein
    function treffer(x, y) {
        if (!sicht || y < kopfhoehe) return -1;
        const lx = x - rand, ly = y - kopfhoehe + oben(), s = Math.floor(lx / zellbreite), z = Math.floor(ly / zellhoehe);
        if (lx < 0 || s >= spalten || ly < 0 || Math.abs(lx - (s + .5) * zellbreite) > trefferbreite / 2 || !liste && ly - z * zellhoehe > zellhoehe - 6) return -1;
        const i = z * spalten + s;
        return i < blick.anzahl ? i : -1;
    }
    function zeige(i) {
        if (!sicht || i < 0) return;
        const o = Math.floor(i / spalten) * zellhoehe, h = sicht.height;
        if (o < oben()) rolle(o - 8, false);
        else if (o + zellhoehe > oben() + h) rolle(o + zellhoehe - h + 8, false);
    }
    function rolle(ziel, sanft) {
        const max = Math.max(0, sicht.contentHeight + sicht.bottomMargin - sicht.height);
        ziel = Math.max(0, Math.min(max, ziel)) + sicht.originY;
        lauf.stop();
        if (!sanft) { sicht.contentY = ziel; return; }
        lauf.from = sicht.contentY; lauf.to = ziel; lauf.start();
    }
    NumberAnimation { id: lauf; target: fl.sicht; property: "contentY"; duration: 140; easing.type: Easing.OutCubic }

    function benenne(i) {
        if (i < 0) return;
        zeige(i);
        umbenannt = i;
        const e = blick.eintrag(i);
        namensfeld.uri = e.uri;
        namensfeld.fehler = "";
        namensfeld.text = D.dateiname(e.uri);
        namensfeld.forceActiveFocus();
        const t = e.ordner ? namensfeld.text.length : D.stammlaenge(namensfeld.text);
        namensfeld.select(0, t);
    }

    Connections {
        target: fl.blick
        function onZeige(i) { Qt.callLater(fl.zeige, i); }
        function onUmbenennen(i) { Qt.callLater(fl.benenne, i); }
        function onOrtGeaendert() { fl.umbenannt = -1; lauf.stop(); auftritt.restart(); if (fl.visible && fl.inhalt.blick === fl.blick) fl.inhalt.fokus(); }
    }
    ParallelAnimation {
        id: auftritt
        NumberAnimation { target: lader; property: "opacity"; from: 0; to: 1; duration: F.dauer; easing.type: Easing.InOutQuad }
        NumberAnimation { target: schub; property: "y"; from: 14; to: 0; duration: F.dauer * 1.4; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } }
    }


    // ---- Tasten
    Keys.onPressed: e => {
        if (umbenannt >= 0) { e.accepted = false; return; }
        const b = blick, strg = e.modifiers & Qt.ControlModifier, um = e.modifiers & Qt.ShiftModifier, alt = e.modifiers & Qt.AltModifier;
        const geh = (d, ganz) => {
            const n = b.anzahl; if (!n) return;
            const i = ganz ? (d < 0 ? 0 : n - 1) : b.fokus < 0 ? (d < 0 ? n - 1 : 0) : Math.max(0, Math.min(n - 1, b.fokus + d));
            b.waehle(i, um ? "bis" : strg ? "nur" : "allein");
            zeige(i);
        };
        const seite = Math.max(1, Math.floor(sicht.height / zellhoehe)) * spalten;
        e.accepted = true;
        switch (e.key) {
        case Qt.Key_Down: if (!(b.fokus >= 0 && b.fokus + spalten >= b.anzahl && Math.floor(b.fokus / spalten) === Math.floor((b.anzahl - 1) / spalten))) geh(spalten); return;
        case Qt.Key_Up: if (b.fokus < 0 || b.fokus >= spalten) geh(-spalten); return;
        case Qt.Key_Right: if (!liste) geh(1); return;
        case Qt.Key_Left: if (!liste) geh(-1); return;
        case Qt.Key_Home: geh(-1, true); return;
        case Qt.Key_End: geh(1, true); return;
        case Qt.Key_PageDown: geh(seite); return;
        case Qt.Key_PageUp: geh(-seite); return;
        case Qt.Key_Return: case Qt.Key_Enter: alt ? inhalt.eigenschaften() : inhalt.oeffne(!!strg); return;
        case Qt.Key_Backspace: b.zurueckMoeglich ? b.zurueck() : b.hoch(); return;
        case Qt.Key_Delete: inhalt.loesche(!!um); return;
        case Qt.Key_F2: inhalt.benenne(); return;
        case Qt.Key_Escape: if (b.suche || b.sonderliste) b.setzeSuche(""); else if (b.filter) b.setzeFilter(""); else b.waehle(-1, "allein"); return;
        case Qt.Key_Menu: menueAmFokus(); return;
        case Qt.Key_F10: if (um) { menueAmFokus(); return; } break;
        }
        if (strg && !alt) {
            switch (e.key) {
            case Qt.Key_A: b.waehleAlle(); return;
            case Qt.Key_C: D.kopiere(inhalt.uris, false); return;
            case Qt.Key_X: if (inhalt.aendern) D.kopiere(inhalt.uris, true); return;
            case Qt.Key_V: if (inhalt.darf) D.fuegeEin(b); return;
            case Qt.Key_Z: D.nimmZurueck(); return;
            case Qt.Key_Space: b.waehle(b.fokus, "um"); return;
            }
        } else if (!alt && e.key === Qt.Key_Space && !getippt) {
            inhalt.schnellblick();
            return;
        } else if (!alt && e.text && e.text >= " ") {
            getippt = getippt === e.text ? e.text : getippt + e.text;
            tippuhr.restart();
            const i = b.beginntMit(getippt);
            if (i >= 0) { b.waehle(i, "allein"); zeige(i); }
            return;
        }
        e.accepted = false;
    }
    Timer { id: tippuhr; interval: 900; onTriggered: fl.getippt = "" }
    function menueAmFokus() {
        const i = Math.max(0, blick.fokus);
        const p = mapToItem(null, rand + (i % spalten + .5) * zellbreite, kopfhoehe + (Math.floor(i / spalten) + .5) * zellhoehe - oben());
        inhalt.menue(p.x, p.y);
    }

    // ---- Spaltenköpfe der Liste
    readonly property var moeglich: ({ zeit: ["Geändert", D.werte.zeitgenau ? 170 : 160], erstellt: ["Erstellt", D.werte.zeitgenau ? 170 : 160], typ: ["Art", 150], endung: ["Endung", 80], umfang: ["Größe", 92],
                                       rechte: ["Rechte", 100], besitzer: ["Besitzer", 100], etikett: ["Etikett", 130] })
    // Von rechts nach links fallen Spalten weg, bis für den Namen genug bleibt; die Größe bleibt am längsten.
    readonly property var gezeigt: {
        let l = D.werte.spalten.slice();
        const summe = () => l.reduce((a, k) => a + moeglich[k][1], 0);
        while (l.length && breit - summe() < (l.length > 1 ? 260 : 165)) { const k = l.filter(x => x !== "umfang"); const weg = k.length ? k[k.length - 1] : l[0]; l = l.filter(x => x !== weg); }
        let x = breit - summe();
        return l.map(k => { const s = { k: k, name: moeglich[k][0], breite: moeglich[k][1], x: x, rechts: k === "umfang" }; x += s.breite; return s; });
    }
    readonly property int sName: gezeigt.length ? gezeigt[0].x : breit
    Item {
        id: kopf
        visible: fl.liste
        x: fl.rand; width: fl.breit; height: fl.kopfhoehe
        z: 3
        Row {
            Repeater {
                model: [["name", "Name", fl.sName]].concat(fl.gezeigt.map(s => [s.k, s.name, s.breite]))
                Rectangle {
                    required property var modelData
                    readonly property bool an: D.werte.spalte === modelData[0]
                    width: modelData[2]; height: 32; y: 3; radius: F.klein; visible: width > 0
                    color: km.containsMouse ? F.kartenhauch : "transparent"
                    T { id: kt; x: modelData[0] === "umfang" ? parent.width - width - 12 : 12; anchors.verticalCenter: parent.verticalCenter; text: modelData[1]; font.pixelSize: 13; font.weight: Font.DemiBold; color: parent.an ? F.akzentwort : F.neben }
                    Z { visible: parent.an; width: 12; height: 12; anchors.verticalCenter: parent.verticalCenter; x: modelData[0] === "umfang" ? kt.x - 17 : kt.x + kt.width + 6; zeichen: "runter"; rotation: D.werte.absteigend ? 0 : 180; farbe: F.akzentwort; strich: 2.4 }
                    MouseArea { id: km; anchors.fill: parent; hoverEnabled: true; onClicked: { if (parent.an) D.setze("absteigend", !D.werte.absteigend); else { D.setze("absteigend", false); D.setze("spalte", modelData[0]); } } }
                }
            }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: F.linie }
    }

    // ---- Ansicht
    Item {
        id: fenster
        anchors { fill: parent; topMargin: fl.kopfhoehe }
        clip: true
        Loader {
            id: lader
            anchors.fill: parent
            transform: Translate { id: schub }
            sourceComponent: fl.liste ? reihen : fl.art === "galerie" ? grosse : kacheln
        }
        // Gummiband
        Rectangle {
            id: band
            property point a
            property bool an: false
            visible: an
            color: Qt.alpha(F.akzent, .16); border.color: F.akzent; radius: 4
        }
    }
    component Raster: GridView {
        leftMargin: fl.rand; rightMargin: 0; bottomMargin: 20
        cellWidth: fl.zellbreite; cellHeight: fl.zellhoehe
        model: fl.blick ? fl.blick.liste : null
        interactive: false
        cacheBuffer: 400
        boundsBehavior: Flickable.StopAtBounds
        move: Transition { NumberAnimation { properties: "x,y"; duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
        displaced: Transition { NumberAnimation { properties: "x,y"; duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
        ScrollBar.vertical: Rollbalken {}
    }
    Component {
        id: kacheln
        Raster {
            delegate: Item {
                id: k
                required property int index
                required property string uri
                required property string name
                required property bool ordner
                required property string gruppe
                required property string endung
                required property string farbe
                required property string zeichen
                required property string vorschau
                required property var inhalt
                required property bool gewaehlt
                required property bool blass
                required property bool verweis
                required property bool fokus
                required property string zeit
                required property string git
                required property string fund
                readonly property bool heiss: maus.zeile === index || fl.zielzeile === index
                width: fl.zellbreite; height: fl.zellhoehe
                Rectangle { visible: k.git !== ""; z: 2; x: (parent.width + fl.groesse) / 2 - 8; y: 14; width: 12; height: 12; radius: 6; color: k.git === "neu" ? "#2ea043" : "#d29922"; border { width: 2; color: F.karte } }
                Component.onCompleted: fl.blick.brauchtVorschau(uri)
                onZeitChanged: fl.blick.brauchtVorschau(uri)
                Accessible.role: Accessible.ListItem
                Accessible.name: name
                Accessible.selected: gewaehlt
                Rectangle {
                    x: (parent.width - width) / 2; y: 4
                    width: fl.trefferbreite; height: Math.min(parent.height - 6, 10 + fl.groesse + 6 + wort.height + 8)
                    radius: F.klein + 2
                    color: fl.zielzeile === k.index ? F.wahl : k.gewaehlt ? F.wahl : Qt.alpha(F.kartenhauch, k.heiss ? 1 : 0)     // nie „transparent“: Das ist durchsichtiges Schwarz und blitzt beim Überblenden dunkel auf
                    border.width: fl.zielzeile === k.index ? 2 : k.gewaehlt || k.fokus && fl.activeFocus ? 1 : 0
                    border.color: fl.zielzeile === k.index || k.gewaehlt ? F.akzent : F.neben
                    Behavior on color { ColorAnimation { duration: F.dauer / 2; easing.type: Easing.InOutQuad } }
                }
                Symbol {
                    x: (parent.width - width) / 2; y: 12 - (k.heiss ? 2 : 0)
                    width: fl.groesse; height: width
                    opacity: k.blass ? .5 : 1
                    ordner: k.ordner; farbe: k.farbe; zeichen: k.zeichen; gruppe: k.gruppe; endung: k.endung; vorschau: k.vorschau; inhalt: k.inhalt; verweis: k.verweis
                    gehoben: k.heiss
                    Behavior on y { NumberAnimation { duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
                }
                T {
                    id: wort
                    visible: fl.umbenannt !== k.index
                    x: (parent.width - width) / 2; y: 12 + fl.groesse + 4
                    width: fl.trefferbreite - 10
                    text: k.name; horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap; maximumLineCount: k.fund ? 1 : 2; lineHeight: .95
                    opacity: k.blass ? .6 : 1
                }
                T { visible: k.fund !== "" && wort.visible; x: wort.x; y: wort.y + wort.height; width: wort.width; text: "„" + k.fund + "“"; horizontalAlignment: Text.AlignHCenter; color: F.akzentwort; font.pixelSize: 12 }
            }
        }
    }
    Component {
        id: grosse
        Raster {
            delegate: Item {
                id: g
                required property int index
                required property string uri
                required property string name
                required property bool ordner
                required property string gruppe
                required property string endung
                required property string farbe
                required property string zeichen
                required property string vorschau
                required property var inhalt
                required property bool gewaehlt
                required property bool blass
                required property bool verweis
                required property bool fokus
                required property string umfang
                required property string zeit
                required property string fund
                readonly property bool heiss: maus.zeile === index || fl.zielzeile === index
                width: fl.zellbreite; height: fl.zellhoehe
                Component.onCompleted: fl.blick.brauchtVorschau(uri)
                onZeitChanged: fl.blick.brauchtVorschau(uri)
                Accessible.role: Accessible.ListItem
                Accessible.name: name
                Rectangle {
                    id: gk
                    x: 7; y: 8 - (g.heiss ? 2 : 0); width: parent.width - 14; height: parent.height - 14
                    Behavior on y { NumberAnimation { duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
                    radius: F.klein + 2
                    color: g.gewaehlt ? F.wahl : Qt.tint(F.karte, Qt.alpha(F.text, F.dunkel ? .07 : .035))
                    border.width: g.gewaehlt || fl.zielzeile === g.index ? 2 : 1
                    border.color: g.gewaehlt || fl.zielzeile === g.index ? F.akzent : F.linie
                    opacity: g.blass ? .55 : 1
                    Schatten { ecke: parent.radius; lagen: g.heiss ? 7 : 3; tief: g.heiss ? 4 : 1; staerke: g.heiss ? 1.2 : .6 }
                    Image {
                        id: foto
                        x: 5; y: 5; width: parent.width - 10; height: parent.height - 44
                        source: g.ordner ? "" : g.vorschau
                        asynchronous: true; fillMode: Image.PreserveAspectCrop; mipmap: true
                        opacity: status === Image.Ready ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: F.dauer; easing.type: Easing.InOutQuad } }
                    }
                    Symbol {
                        visible: foto.status !== Image.Ready
                        anchors.centerIn: foto
                        width: Math.min(foto.height * .92, 128); height: width
                        ordner: g.ordner; farbe: g.farbe; zeichen: g.zeichen; gruppe: g.gruppe; endung: g.endung; inhalt: g.inhalt; verweis: g.verweis; gehoben: g.heiss
                    }
                    Z { visible: foto.status === Image.Ready && g.gruppe === "film"; anchors.centerIn: foto; width: 40; height: 40; zeichen: "spiel"; farbe: "white"; strich: 2.4 }
                    Rectangle {
                        visible: g.fund !== ""
                        x: 5; y: foto.y + foto.height - height; width: foto.width; height: 24
                        color: Qt.alpha(F.karte, .92)
                        T { anchors { fill: parent; leftMargin: 8; rightMargin: 8 } verticalAlignment: Text.AlignVCenter; text: "„" + g.fund + "“"; color: F.akzentwort; font.pixelSize: 12 }
                    }
                    T { visible: fl.umbenannt !== g.index; x: 11; y: parent.height - 34; width: parent.width - 22 - gu.width - 8; height: 28; verticalAlignment: Text.AlignVCenter; text: g.name }
                    T { id: gu; visible: fl.umbenannt !== g.index; anchors { right: parent.right; rightMargin: 12 } y: parent.height - 34; height: 28; verticalAlignment: Text.AlignVCenter; text: g.umfang; color: F.neben; font.pixelSize: 12 }
                }
            }
        }
    }
    Component {
        id: reihen
        ListView {
            leftMargin: fl.rand; bottomMargin: 20
            model: fl.blick ? fl.blick.liste : null
            interactive: false
            cacheBuffer: 300
            boundsBehavior: Flickable.StopAtBounds
            move: Transition { NumberAnimation { properties: "y"; duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
            displaced: Transition { NumberAnimation { properties: "y"; duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
            ScrollBar.vertical: Rollbalken {}
            delegate: Item {
                id: r
                required property int index
                required property string uri
                required property string name
                required property bool ordner
                required property string gruppe
                required property string endung
                required property string farbe
                required property string zeichen
                required property string vorschau
                required property bool gewaehlt
                required property bool blass
                required property bool verweis
                required property bool fokus
                required property string zeit
                required property string typ
                required property string umfang
                required property string ort
                required property string erstellt
                required property string rechte
                required property string besitzer
                required property string etikett
                required property string git
                required property string fund
                readonly property bool heiss: maus.zeile === index
                width: fl.breit; height: fl.zellhoehe
                Component.onCompleted: fl.blick.brauchtVorschau(uri)
                onZeitChanged: fl.blick.brauchtVorschau(uri)
                Accessible.role: Accessible.ListItem
                Accessible.name: name
                Rectangle {
                    y: 1; width: parent.width; height: parent.height - 2; radius: F.klein
                    color: r.gewaehlt || fl.zielzeile === r.index ? F.wahl : r.heiss ? F.kartenhauch : "transparent"
                    border.width: fl.zielzeile === r.index ? 2 : r.fokus && fl.activeFocus ? 1 : 0
                    border.color: fl.zielzeile === r.index || r.gewaehlt ? F.akzent : F.neben
                    Rectangle { visible: r.gewaehlt; width: 3; height: 18; radius: 1.5; color: F.akzent; anchors.verticalCenter: parent.verticalCenter }
                }
                Symbol { x: 10; anchors.verticalCenter: parent.verticalCenter; width: Math.min(34, fl.zellhoehe - 10); height: width; opacity: r.blass ? .5 : 1; ordner: r.ordner; farbe: r.farbe; gruppe: r.gruppe; endung: r.endung; vorschau: r.vorschau; verweis: r.verweis }
                T { id: rn; visible: fl.umbenannt !== r.index; x: 50; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, fl.sName - 62); text: r.name; opacity: r.blass ? .6 : 1 }
                T { visible: r.ort !== "" || r.fund !== ""; x: rn.x + rn.width + 12; anchors.verticalCenter: parent.verticalCenter; width: Math.max(0, fl.sName - x - 10); text: r.fund ? "„" + r.fund + "“" : "in " + r.ort; color: r.fund ? F.akzentwort : F.neben; font.pixelSize: 12 }
                Repeater {
                    model: fl.gezeigt
                    T { required property var modelData; x: modelData.x + (modelData.rechts ? 0 : 12); width: modelData.breite - (modelData.rechts ? 12 : 16); anchors.verticalCenter: parent.verticalCenter; horizontalAlignment: modelData.rechts ? Text.AlignRight : Text.AlignLeft; text: r[modelData.k]; color: F.neben; font.family: modelData.k === "rechte" ? "monospace" : F.d.schrift }
                }
                Rectangle { visible: r.git !== ""; x: 1; anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 3.5; color: r.git === "neu" ? "#2ea043" : "#d29922" }
            }
        }
    }

    // ---- Maus
    MouseArea {
        id: maus
        anchors { fill: parent; topMargin: fl.kopfhoehe; rightMargin: 12 }
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        property int zeile: -1
        property int unten: -1
        property point ab
        property bool spaeter: false
        property bool ziehbar: false
        property bool dazu: false
        function hier(m) { return fl.treffer(m.x, m.y + fl.kopfhoehe); }
        onExited: zeile = -1
        onPressed: m => {
            fl.forceActiveFocus();
            const i = hier(m);
            unten = i; ab = Qt.point(m.x, m.y + fl.oben()); spaeter = false; dazu = !!(m.modifiers & Qt.ControlModifier);
            if (m.button === Qt.RightButton) { fl.blick.waehle(i, i < 0 ? "allein" : "rechts"); return; }
            if (m.button === Qt.MiddleButton) return;
            if (i < 0) { ziehbar = false; if (!dazu) fl.blick.waehle(-1, "allein"); return; }
            const schon = fl.blick.istGewaehlt(i);
            ziehbar = !fl.liste || schon || m.x < fl.rand + fl.sName * .75;
            if (m.modifiers & Qt.ShiftModifier) fl.blick.waehle(i, "bis");
            else if (dazu) fl.blick.waehle(i, "um");
            else if (schon) spaeter = true;
            else fl.blick.waehle(i, "allein");
        }
        onPositionChanged: m => {
            zeile = hier(m);
            if (!(pressedButtons & Qt.LeftButton)) return;
            const weit = Math.abs(m.x - ab.x) + Math.abs(m.y + fl.oben() - ab.y) > 8;
            if (!band.an && weit) {
                if (unten >= 0 && ziehbar) {
                    spaeter = false;
                    const e = fl.blick.eintrag(unten), i = unten;
                    unten = -1; ziehbar = true;
                    if (!fl.blick.istGewaehlt(i)) return;
                    const bild = e.vorschau ? e.vorschau.split("?")[0] : e.ordner ? "ordner/ganz/" + F.hex(e.farbe || F.ordner) : "blatt/" + e.gruppe + "/" + e.endung;
                    D.ziehe(fl.inhalt.uris, bild);
                    return;
                }
                if (unten >= 0 || !ziehbar) band.an = true;
            }
            if (band.an) { spann(m.x, m.y); randlauf.running = m.y < 0 || m.y > height; }
        }
        function spann(x, y) {
            const o = fl.oben(), y1 = ab.y - o;
            x = Math.max(0, Math.min(width, x));
            band.x = Math.min(ab.x, x); band.width = Math.abs(x - ab.x);
            band.y = Math.min(y1, y); band.height = Math.abs(y - y1);
            const nummern = [], n = fl.blick.anzahl, von = Math.max(0, Math.floor((band.y + o) / fl.zellhoehe)), bis = Math.floor((band.y + band.height + o) / fl.zellhoehe);
            const luft = (fl.zellbreite - fl.trefferbreite) / 2;
            for (let z = von; z <= bis; z++)
                for (let s = 0; s < fl.spalten && z * fl.spalten + s < n; s++) {
                    const l = fl.rand + s * fl.zellbreite + luft;
                    if (band.x + band.width > l && band.x < l + fl.trefferbreite) nummern.push(z * fl.spalten + s);
                }
            const k = nummern.join();
            if (k !== letzte) { letzte = k; fl.blick.waehleMehrere(nummern, dazu); }
        }
        property string letzte: ""
        onReleased: { band.an = false; randlauf.stop(); letzte = ""; ziehbar = true; }
        onCanceled: { band.an = false; randlauf.stop(); letzte = ""; }
        onClicked: m => {
            const i = hier(m);
            if (m.button === Qt.RightButton) { const p = mapToItem(null, m.x, m.y); fl.inhalt.menue(p.x, p.y); }
            else if (m.button === Qt.MiddleButton) { const e = fl.blick.eintrag(i); if (e && e.ordner) fl.inhalt.fenster.neuerReiter(e.uri, true); }
            else {
                if (spaeter && i >= 0) fl.blick.waehle(i, "allein");
                if (D.werte.einklick && i >= 0 && i === unten && !(m.modifiers & (Qt.ControlModifier | Qt.ShiftModifier))) fl.inhalt.oeffne(false);
            }
        }
        onDoubleClicked: m => {
            if (D.werte.einklick || m.button !== Qt.LeftButton || m.modifiers & (Qt.ControlModifier | Qt.ShiftModifier)) return;
            if (hier(m) >= 0) fl.inhalt.oeffne(false); else fl.blick.hoch();
        }
        onWheel: w => {
            if (w.modifiers & Qt.ControlModifier) { D.setze("groesse", Math.max(48, Math.min(256, fl.groesse + (w.angleDelta.y > 0 ? 16 : -16)))); return; }
            if (w.pixelDelta.y) fl.rolle(fl.oben() - w.pixelDelta.y, false);
            else fl.rolle((lauf.running ? lauf.to - fl.sicht.originY : fl.oben()) - w.angleDelta.y * 1.1, true);
        }
        Timer { id: randlauf; interval: 16; repeat: true; onTriggered: { fl.rolle(fl.oben() + (maus.mouseY < 0 ? maus.mouseY : maus.mouseY - maus.height) * .25, false); maus.spann(maus.mouseX, maus.mouseY); } }
    }

    // ---- Dateien hierher ziehen
    DropArea {
        id: ablage
        anchors { fill: parent; topMargin: fl.kopfhoehe }
        property int alt: -2
        function pruefe(d) {
            const i = fl.treffer(d.x, d.y + fl.kopfhoehe);
            if (i === alt) return;
            alt = i;
            const e = fl.blick.eintrag(i);
            let was = e && e.ordner ? D.zugart(d.urls, e.uri, 0) : "";
            fl.zielzeile = was ? i : -1;
            if (!was && fl.blick.schreibbar) was = D.zugart(d.urls, fl.blick.uri, 0);
            fl.zielwort = !was ? "" : (was === "kopieren" ? "Hierher kopieren" : was === "papierkorb" ? "In den Papierkorb" : "Hierher verschieben");
            if (fl.zielzeile >= 0) { fl.zielwort = (was === "kopieren" ? "Kopieren nach „" : "Verschieben nach „") + e.name + "“"; aufspringen.restart(); } else aufspringen.stop();
        }
        function weg() { alt = -2; fl.zielzeile = -1; fl.zielwort = ""; aufspringen.stop(); }
        onEntered: d => pruefe(d)
        onPositionChanged: d => pruefe(d)
        onExited: weg()
        onDropped: d => {
            const e = fl.blick.eintrag(fl.zielzeile);
            if (fl.zielwort) D.abgelegt(d.urls, e ? e.uri : fl.blick.uri, 0);
            d.accept(Qt.CopyAction);
            weg();
        }
        Timer { id: aufspringen; interval: 1100; onTriggered: { const e = fl.blick.eintrag(fl.zielzeile); if (e) { ablage.weg(); fl.blick.gehe(e.uri); } } }
        Rectangle {
            visible: fl.zielwort !== "" && ablage.containsDrag
            x: Math.max(4, Math.min(ablage.width - width - 4, ablage.drag.x + 24)); y: Math.min(ablage.height - 34, ablage.drag.y + 70)
            width: zt.implicitWidth + 22; height: 28; radius: F.klein; color: F.akzent
            Schatten { ecke: F.klein }
            T { id: zt; anchors.centerIn: parent; text: fl.zielwort; color: F.akzenttext; font.pixelSize: 13; font.weight: Font.DemiBold }
        }
    }
    Rectangle { anchors.fill: parent; visible: ablage.containsDrag && fl.zielwort !== "" && fl.zielzeile < 0; color: "transparent"; radius: F.ecke; border.width: 2; border.color: F.akzent }

    // ---- Umbenennen an Ort und Stelle
    Feld {
        id: namensfeld
        property string uri: ""
        property string fehler: ""
        readonly property int i: Math.max(0, fl.umbenannt)
        visible: fl.umbenannt >= 0
        width: fl.liste ? Math.min(420, fl.sName - 50) : Math.max(fl.trefferbreite, 170)
        height: 30
        x: fl.liste ? fl.rand + 42 : Math.max(4, Math.min(fl.width - width - 4, fl.rand + (i % fl.spalten + .5) * fl.zellbreite - width / 2))
        y: fl.kopfhoehe + Math.floor(i / fl.spalten) * fl.zellhoehe - (fl.sicht ? fl.sicht.contentY - fl.sicht.originY : 0) + (fl.liste ? 4 : fl.art === "galerie" ? fl.zellhoehe - 40 : fl.groesse + 14)
        horizontalAlignment: fl.liste ? TextInput.AlignLeft : TextInput.AlignHCenter
        leftPadding: 8; rightPadding: 8
        Accessible.name: "Neuer Name"
        function fertig(behalte) {
            if (fl.umbenannt < 0) return;
            const f = D.benenne(fl.blick, uri, text.trim());
            if (f && behalte) { fehler = f; return; }
            fl.umbenannt = -1;
            if (behalte) fl.forceActiveFocus();
        }
        Keys.onReturnPressed: fertig(true)
        Keys.onEnterPressed: fertig(true)
        onTextEdited: fehler = ""
        onActiveFocusChanged: if (!activeFocus) fertig(false)
        Keys.onEscapePressed: { fl.umbenannt = -1; fl.forceActiveFocus(); }
        Rectangle {
            visible: namensfeld.fehler !== ""
            y: parent.height + 4; width: ft.implicitWidth + 20; height: 28; radius: F.klein; color: "#c42b1c"
            T { id: ft; anchors.centerIn: parent; text: namensfeld.fehler; color: "white"; font.pixelSize: 13 }
        }
    }

    // ---- Leer, lädt oder geht nicht
    Column {
        id: leer
        visible: !!fl.blick && fl.blick.anzahl === 0 && (!fl.blick.laedt || warte.lang)
        anchors.centerIn: parent
        spacing: 8
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 92; height: 92; radius: 46; color: Qt.alpha(F.akzent, .13)
            Z {
                anchors.centerIn: parent; width: 44; height: 44; strich: 1.4; farbe: F.akzentwort
                zeichen: !fl.blick ? "" : fl.blick.laedt ? "neustart" : fl.blick.fehler ? "schloss" : fl.blick.suche ? "lupe" : fl.blick.papierkorb ? "muell" : "ordner"
                RotationAnimation on rotation { running: leer.visible && !!fl.blick && fl.blick.laedt; loops: Animation.Infinite; from: 0; to: 360; duration: 1100; onRunningChanged: if (!running) parent.rotation = 0 }
            }
        }
        T { anchors.horizontalCenter: parent.horizontalCenter; font.pixelSize: 16; font.weight: Font.DemiBold; text: !fl.blick ? "" : fl.blick.laedt ? "Einen Moment …" : fl.blick.fehler ? "Das geht gerade nicht" : fl.blick.suche ? "Nichts gefunden" : fl.blick.papierkorb ? "Der Papierkorb ist leer" : fl.blick.uri.startsWith("network:") ? "Keine anderen Computer gefunden" : "Hier ist noch nichts" }
        T { anchors.horizontalCenter: parent.horizontalCenter; width: Math.min(implicitWidth, fl.width - 40, 520); wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter; color: F.neben; text: !fl.blick || fl.blick.laedt ? "" : fl.blick.fehler || (fl.blick.sonderliste ? "Hier liegt nichts doppelt." : fl.blick.filter ? "Der Filter lässt gerade nichts durch." : fl.blick.suche ? "Such auch in einem anderen Ordner oder versuch ein anderes Wort." : fl.blick.schreibbar ? "Zieh Dateien hierher oder klick oben auf „Neu“." : "") }
        // Eine Verbindung ins Netz ist gescheitert: gleich hier weitermachen können
        Row {
            visible: !!fl.blick && fl.blick.netzhilfe === "ordner"
            anchors.horizontalCenter: parent.horizontalCenter; topPadding: 8; spacing: 8
            Feld { id: freigabe; width: Math.min(260, fl.width - 150); placeholderText: "Name des Ordners"; Accessible.name: "Name des Ordners"; onVisibleChanged: if (visible) { text = ""; forceActiveFocus(); } onAccepted: fl.blick.oeffneFreigabe(text) }
            Knopf { text: "Öffnen"; betont: true; enabled: freigabe.text.trim() !== ""; onClicked: fl.blick.oeffneFreigabe(freigabe.text) }
        }
        Row {
            visible: !!fl.blick && fl.blick.netzhilfe !== ""
            anchors.horizontalCenter: parent.horizontalCenter; topPadding: 8; spacing: 8
            Knopf { text: "Noch einmal versuchen"; onClicked: fl.blick.neuLaden() }
            Knopf { text: "Fehler suchen"; onClicked: D.fehlersuche() }
        }
    }
    Timer {
        id: warte
        property bool lang: false
        interval: 350; running: !!fl.blick && fl.blick.laedt
        onRunningChanged: if (!running) lang = false
        onTriggered: lang = true
    }
}
