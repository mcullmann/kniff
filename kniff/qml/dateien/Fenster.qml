import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic

Window {
    id: w
    property var ersteOrte: []
    property int versatz: 0
    property var mitgebracht: null          // Platz und Reiter, wenn das Fenster aus einem herausgezogenen Reiter entsteht
    property int nr: 0                      // Nummer des Fensters auf dem Bildschirm
    property var reiter: []                 // Ordner (Blick) und Gäste (Terminal, Browser), bunt gemischt
    property int aktuell: 0
    readonly property var jetzt: reiter[aktuell] || null
    readonly property var gast: jetzt && jetzt.gast ? jetzt : null
    // Ist ein Gast vorn, wartet dahinter der zuletzt gezeigte Ordner. Gibt es keinen, steht dort ein Ersatz, den niemand sieht.
    property var letzter: null
    property var ersatz: null
    readonly property var reiterblick: jetzt && !gast ? jetzt : reiter.includes(letzter) ? letzter : reiter.find(b => !b.gast) || ersatz || null
    property bool schliesst: false          // Das Fenster geht zu, sobald alle Gäste weg sind.
    property var zweiter: null              // die rechte Hälfte, wenn das Fenster geteilt ist
    property int seite: 0
    readonly property bool geteilt: zweiter !== null
    readonly property var blick: seite && zweiter ? zweiter : reiterblick
    readonly property var drueben: seite ? reiterblick : zweiter
    property var geschlossen: []
    readonly property bool gross: visibility === Window.Maximized || visibility === Window.FullScreen
    readonly property bool schmal: width < 760
    signal zu()

    title: gast ? gast.titel : blick ? blick.titel : "Dateien"
    flags: Qt.Window | Qt.FramelessWindowHint
    color: F.rahmen
    minimumWidth: 480
    minimumHeight: 340

    function setzeReiter(liste, vorn) {
        if (!liste.length) { reiter = []; close(); return; }
        if (!ersatz && !liste.some(b => !b.gast))
            ersatz = D.blick("kniff:start");
        reiter = liste;
        aktuell = Math.max(0, Math.min(liste.length - 1, vorn));
        Qt.callLater(zeigeStand);
    }
    function zeigeStand() {
        if (jetzt && !gast) letzter = jetzt;
        if (nr) G.zeige(nr, gast);
        if (!gast) inhalt.fokus();
    }
    function fuegeEin(neue, stelle, zeigen) {
        const l = reiter.slice(), vorn = jetzt;
        for (const b of neue)
            if (b.gast) b.weg.connect(() => gastWeg(b));
        l.splice(stelle, 0, ...neue);
        setzeReiter(l, zeigen ? l.indexOf(zeigen) : vorn ? l.indexOf(vorn) : 0);
    }
    function neuerReiter(uri, hinten) {
        schliesst = false;
        const b = D.blick(uri);
        fuegeEin([b], reiter.length, hinten ? null : b);
    }
    // „Dazu“: ein Terminal im gerade gezeigten Ordner oder der Browser, gleich neben dem jetzigen Reiter
    function neuerGast(art) {
        schliesst = false;
        const g = G.neu(art, blick && blick.uri.startsWith("file:") ? blick.pfad : "");
        if (g) fuegeEin([g], aktuell + 1, g);
    }
    function nimmHeraus(i) {
        const neu = i < aktuell || aktuell === reiter.length - 1 ? aktuell - 1 : aktuell;
        setzeReiter(reiter.filter((_, k) => k !== i), neu);
    }
    function gastWeg(g) {
        const i = reiter.indexOf(g);
        if (i < 0) return;
        if (schliesst && !reiter.some(b => b.gast && b !== g)) { reiter = reiter.filter(b => b !== g); close(); }
        else nimmHeraus(i);
    }
    function schliesseReiter(i) {
        const b = reiter[i];
        if (b.gast) {           // Er fragt vielleicht noch nach, deshalb kommt er dazu nach vorn.
            springe(i);
            G.schliesse(b);
            return;
        }
        if (reiter.length < 2) { close(); return; }
        if (!b.start) geschlossen = geschlossen.concat([b.uri]).slice(-20);
        nimmHeraus(i);
        D.schliesse(b);
    }
    // Ein Reiter wurde aus der Reihe gezogen und losgelassen: in ein anderes Fenster oder ins Freie.
    function lassLos(i) {
        const b = reiter[i], z = G.ziel(nr);
        if (!b || z.nr === nr) return;
        const allein = reiter.length < 2;
        if (z.art === "dateien") {
            G.fenster(z.nr).nimmAuf(b);         // zuerst: Mit dem letzten Reiter schließt dieses Fenster und nähme den Gast mit
            nimmHeraus(i);
        } else if (z.art === "terminal" && b.art !== "terminal") {      // Aus dem Terminalfenster wird ein gemischtes.
            if (b.gast && !b.da) return;
            D.neuesFensterMit(b, G.platz_von(z.nr), String(z.nr));
            nimmHeraus(i);
        } else if (b.gast) {
            if (b.da) G.heraus(b, z.nr);
        } else if (!allein) {
            nimmHeraus(i);
            const m = G.maus();
            D.neuesFensterMit(b, [m[0] / Screen.devicePixelRatio - 60, m[1] / Screen.devicePixelRatio - 20, width, height], "");
        }
    }
    function nimmAuf(b) {
        fuegeEin([b], reiter.length, b);
        zeigeStand();
        raise(); requestActivate();
    }
    function alsFenster(i) {
        const b = reiter[i];
        if (b.gast) { G.heraus(b, 0); return; }
        nimmHeraus(i);
        D.neuesFensterMit(b, [x + 48, y + 48, width, height], "");
    }
    function wohin() {          // Fenster, die sich als Reiter hereinholen lassen
        return G.offene().map(o => ({ name: o.titel, zeichen: o.art === "browser" ? "welt" : "terminal", tu: () => G.hole(nr, o) }));
    }
    function neumenue(x, y) {
        const offen = wohin(), t = id => inhalt.befehle_.taste(id);
        menue.zeige([{ name: "Ordner", zeichen: "ordner", taste: t("reiterneu"), tu: () => neuerReiter(blick ? blick.uri : "kniff:start") },
                     { name: "Terminal", zeichen: "terminal", taste: t("terminalneu"), tu: () => neuerGast("terminal") },
                     { name: "Browser", zeichen: "welt", taste: t("browserneu"), tu: () => neuerGast("browser") }]
            .concat(offen.length ? [{ trenner: true }, { name: "Offenes Fenster hereinholen", titel: true }] : [], offen.slice(0, 8)), x, y);
    }
    function reitermenue(i, x, y) {
        const b = reiter[i], terminal = b.gast && b.art === "terminal" && b.da;
        menue.zeige([b.gast && b.da || !b.gast && reiter.length > 1 ? { name: "Als eigenes Fenster", zeichen: "fenster", tu: () => alsFenster(i) } : null,
                     terminal ? { name: "Terminal halbieren", zeichen: "seitenblick", tu: () => G.tue(b, "2") } : null,
                     terminal ? { name: "Terminal vierteln", zeichen: "kacheln", tu: () => G.tue(b, "4") } : null,
                     { trenner: true },
                     { name: "Reiter schließen", zeichen: "zu", tu: () => schliesseReiter(i) }], x, y);
    }
    function wiederReiter() {
        if (!geschlossen.length) return;
        neuerReiter(geschlossen[geschlossen.length - 1]);
        geschlossen = geschlossen.slice(0, -1);
    }
    function teile() {
        const b = zweiter;
        seite = 0;
        zweiter = b ? null : D.blick(reiterblick.uri);
        if (b) D.schliesse(b); else seite = 1;
        inhalt.fokus();
    }
    Connections { target: D; function onWerteGeaendert() { if (w.geteilt && !D.werte.bastler) w.teile(); } }
    function wechsle(um) { schliesst = false; aktuell = (aktuell + um + reiter.length) % reiter.length; }
    function springe(i) { schliesst = false; if (i < reiter.length) aktuell = i; }
    Instantiator {      // Ist ein Gast vorn, greift gaeste.py dieselben Tasten ab.
        model: 9
        Shortcut { required property int index; sequence: "Alt+" + (index + 1); onActivated: w.springe(index) }
    }
    function schiebe(um) {
        const j = Math.max(0, Math.min(reiter.length - 1, aktuell + um)), l = reiter.slice(), b = l.splice(aktuell, 1)[0];
        l.splice(j, 0, b);
        setzeReiter(l, j);
    }
    Connections {
        target: G
        function onWeiter(wirt, um) { if (wirt === w.nr) w.wechsle(um); }
        function onSpringe(wirt, i) { if (wirt === w.nr) w.springe(i); }
        function onSchiebe(wirt, um) { if (wirt === w.nr) w.schiebe(um); }
        function onDazu(wirt, art, ort) { if (wirt === w.nr) { if (art === "browser") w.neuerGast(art); else w.neuerReiter(ort); } }
        function onKommt(wirt, g, wohin, zeigen) {
            if (wirt !== w.nr) return;
            const nach = w.reiter.findIndex(b => b.gast && b.nummer === wohin);
            w.fuegeEin([g], wohin === "vorn" ? 0 : nach < 0 ? w.reiter.length : nach + 1, zeigen ? g : null);
        }
    }
    readonly property int rand: gross ? 0 : 5
    onRandChanged: if (nr) G.raender(nr, kopf.height, rand)
    function oeffneEintrag(e, neu) {
        if (e.uri.startsWith("laufwerk:") || e.uri.startsWith("geheim:"))
            D.bindeEin(e.uri, blick);
        else if (neu)
            neuerReiter(e.uri, true);
        else
            blick.gehe(e.uri);
    }
    Component.onCompleted: {
        // Einmal setzen, nicht binden: Sonst zöge jede Größenänderung das Fenster wieder in die Mitte.
        const p = mitgebracht ? mitgebracht.platz : [];
        width = Math.min(p[2] || D.werte.fenster[0], Screen.width - 20);
        height = Math.min(p[3] || D.werte.fenster[1], Screen.height - 20);
        x = p.length ? p[0] : Screen.virtualX + Math.max(0, (Screen.width - width) / 2) + versatz * 28;
        y = p.length ? Math.max(Screen.virtualY, p[1]) : Screen.virtualY + Math.max(0, (Screen.height - height) / 2 - 20) + versatz * 28;
        nr = G.melde_an(w);
        G.raender(nr, kopf.height, rand);
        for (const o of ersteOrte)
            neuerReiter(o, reiter.length > 0);
        if (mitgebracht && mitgebracht.reiter.length) {
            fuegeEin(mitgebracht.reiter, 0, mitgebracht.reiter[0]);
            zeigeStand();
        }
        if (mitgebracht && mitgebracht.terminal)
            G.hole(nr, { art: "terminal", nr: mitgebracht.terminal, wohin: "vorn" });
        if (mitgebracht && mitgebracht.dazu)
            neuerGast(mitgebracht.dazu);
    }
    onClosing: e => {
        const gaeste = reiter.filter(b => b.gast);
        if (gaeste.length) {            // erst dürfen alle Gäste gehen, das letzte „weg“ schließt dann das Fenster
            e.accepted = false;
            schliesst = true;
            for (const g of gaeste) G.schliesse(g);
            return;
        }
        if (!gross && height < Screen.desktopAvailableHeight - 90)      // eine angedockte Hälfte ist keine Wunschgröße
            D.setze("fenster", [width, height]);
        if (reiter.length)
            D.merkeReiter(reiter.filter(b => !b.gast).map(b => b.uri));
        for (const b of reiter.concat(zweiter ? [zweiter] : [], ersatz ? [ersatz] : []))
            D.schliesse(b);
        G.melde_ab(nr);
        zu();
    }
    onAktuellChanged: { seite = 0; Qt.callLater(zeigeStand); }
    onActiveChanged: if (active && !gast && !(activeFocusItem && activeFocusItem.activeFocus && activeFocusItem !== contentItem)) inhalt.fokus()

    // Der Hintergrund: das Bild des Schreibtischs, stark getönt
    Image {
        anchors.fill: parent
        source: F.d.grund ? "image://datei/grund/" + F.d.grund : ""
        fillMode: Image.PreserveAspectCrop
        smooth: true
    }
    Rectangle { anchors.fill: parent; color: F.rahmen; opacity: F.d.grund ? 1 - D.werte.grundstaerke / 100 : 1 }
    Rectangle {
        width: parent.width; height: 190
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.alpha(F.akzent, F.dunkel ? .16 : .12) }
            GradientStop { position: 1; color: Qt.alpha(F.akzent, 0) }
        }
    }

    // ---- Titelzeile mit Reitern
    Item {
        id: kopf
        width: parent.width; height: 46
        // Ein Reiter aus einem Terminalfenster: GTK bietet ihn unter eigenen Namen an, geholt wird er über D-Bus.
        function reiterkommt(d) { return d.formats.includes("GTK_NOTEBOOK_TAB"); }
        function nimmReiter(d) { d.accept(Qt.MoveAction); G.hole_gezogenen(w.nr); }
        DropArea {
            anchors.fill: parent
            onEntered: d => { d.accepted = kopf.reiterkommt(d); }
            onDropped: d => { if (kopf.reiterkommt(d)) kopf.nimmReiter(d); }
        }
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton
            property point ab
            onPressed: m => ab = Qt.point(m.x, m.y)
            onPositionChanged: m => { if (pressed && Math.abs(m.x - ab.x) + Math.abs(m.y - ab.y) > 6) w.startSystemMove(); }
            onDoubleClicked: w.gross ? w.showNormal() : w.showMaximized()
        }
        Row {
            id: reiterreihe
            x: F.d.links ? rahmenknoepfe.width + 22 : 10; y: 7; spacing: 4
            readonly property real breite: Math.min(214, (kopf.width - 238) / Math.max(1, w.reiter.length) - 4)
            Repeater {
                model: w.reiter.length      // nicht die Liste selbst: Sonst entstünden beim Verschieben alle Schilder neu, und die Maus verlöre den Reiter
                Rectangle {
                    id: r
                    required property int index
                    readonly property var modelData: w.reiter[index] || null
                    readonly property bool an: index === w.aktuell
                    width: reiterreihe.breite; height: 34
                    radius: F.klein + 1
                    color: an ? F.karte : Qt.alpha(F.text, rm.containsMouse || ziel.containsDrag ? .1 : .035)
                    border.width: an ? 1 : 0; border.color: Qt.alpha(F.linie, .9)
                    Behavior on color { ColorAnimation { duration: F.dauer / 2 } }
                    Schatten { visible: r.an; ecke: r.radius; staerke: .6; tief: 1 }
                    Rectangle { visible: r.an; width: 26; height: 3; radius: 1.5; color: F.akzent; anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter } }
                    Z { id: rz; x: 11; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; zeichen: r.modelData && r.modelData.gast ? (r.modelData.art === "browser" ? "welt" : "terminal") : r.modelData && r.modelData.start ? "heim" : r.modelData && r.modelData.papierkorb ? "muell" : r.modelData && r.modelData.etikett ? "fahne" : "ordner"; farbe: r.an ? F.akzent : F.neben }
                    T { anchors { left: rz.right; leftMargin: 8; right: rx.left; verticalCenter: parent.verticalCenter } text: r.modelData ? r.modelData.titel : ""; color: r.an ? F.text : F.neben; font.weight: r.an ? Font.DemiBold : Font.Normal }
                    MouseArea {
                        id: rm
                        anchors.fill: parent; hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
                        property bool draussen: false       // aus der Reihe gezogen
                        onPressed: m => { if (m.button === Qt.LeftButton) w.springe(r.index); }
                        onClicked: m => {
                            if (m.button === Qt.MiddleButton) w.schliesseReiter(r.index);
                            else if (m.button === Qt.RightButton) { const p = mapToGlobal(m.x, m.y); w.reitermenue(r.index, p.x, p.y); }
                        }
                        onReleased: if (draussen) { draussen = false; fahne.visible = false; w.lassLos(w.aktuell); }
                        onCanceled: { draussen = false; fahne.visible = false; }
                        onPositionChanged: m => {
                            if (!(pressedButtons & Qt.LeftButton)) return;
                            const imKopf = mapToItem(kopf, m.x, m.y), p = mapToGlobal(m.x, m.y);
                            draussen = imKopf.y < -24 || imKopf.y > kopf.height + 24 || imKopf.x < -24 || imKopf.x > kopf.width + 24;
                            fahne.text = w.jetzt.titel;
                            fahne.x = p.x + 14; fahne.y = p.y + 14;
                            fahne.visible = draussen;
                            if (draussen) return;
                            const j = Math.max(0, Math.min(w.reiter.length - 1, Math.floor(mapToItem(reiterreihe, m.x, 0).x / (reiterreihe.breite + 4))));
                            if (j !== w.aktuell) {
                                w.schiebe(j - w.aktuell);
                            }
                        }
                    }
                    Rectangle {
                        id: rx
                        visible: rm.containsMouse || xm.containsMouse || r.an
                        anchors { right: parent.right; rightMargin: 7; verticalCenter: parent.verticalCenter }
                        width: 22; height: 22; radius: F.klein - 1
                        color: Qt.alpha(F.text, xm.containsMouse ? .14 : 0)
                        Z { anchors.centerIn: parent; width: 13; height: 13; zeichen: "zu"; strich: 2; farbe: F.neben }
                        MouseArea { id: xm; anchors.fill: parent; hoverEnabled: true; onClicked: w.schliesseReiter(r.index) }
                    }
                    DropArea {
                        id: ziel
                        anchors.fill: parent
                        onEntered: d => { if (kopf.reiterkommt(d)) d.accept(Qt.MoveAction); else aufspringen.restart(); }
                        onExited: aufspringen.stop()
                        onDropped: d => {
                            aufspringen.stop();
                            if (kopf.reiterkommt(d)) { kopf.nimmReiter(d); return; }
                            if (r.modelData.gast) { G.dateien(r.modelData, d.urls); d.accept(Qt.CopyAction); return; }
                            D.abgelegt(d.urls, r.modelData.uri, Qt.NoModifier); d.accept(Qt.CopyAction);
                        }
                        Timer { id: aufspringen; interval: 600; onTriggered: w.aktuell = r.index }
                    }
                }
            }
            Taster { anchors.verticalCenter: parent.verticalCenter; hoehe: 30; zeichen: "neureiter"; hilfe: "Neuer Reiter (Strg+T)"; onClicked: w.neuerReiter("kniff:start") }
            Taster { id: dazu; anchors.verticalCenter: parent.verticalCenter; hoehe: 30; implicitWidth: 24; zeichen: "runter"; hilfe: "Terminal oder Browser als Reiter"; onClicked: { const p = mapToGlobal(0, height + 5); w.neumenue(p.x, p.y); } }
        }
        Row {
            id: rahmenknoepfe
            HoverHandler { id: knopfmaus }
            readonly property bool ampel: F.d.ampel.length > 0
            x: F.d.links ? (ampel ? 12 : 6) : parent.width - width - (ampel ? 12 : 6)
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2
            Repeater {
                // rechts wie bei Windows, links wie beim Mac: Schließen liegt immer außen
                model: F.d.links ? [2, 0, 1] : [0, 1, 2]
                Rectangle {
                    required property int modelData
                    readonly property int index: modelData
                    readonly property var art: [["klein", "Verkleinern"], [w.gross ? "normal" : "gross", w.gross ? "Wieder kleiner" : "Vergrößern"], ["zu", "Schließen"]][index]
                    readonly property bool ampel: rahmenknoepfe.ampel
                    width: ampel ? 22 : 42; height: ampel ? 26 : 32; radius: F.klein
                    color: ampel || !km.containsMouse ? "transparent" : index === 2 ? "#c42b1c" : Qt.alpha(F.text, .1)
                    Accessible.role: Accessible.Button
                    Accessible.name: art[1]
                    Rectangle {
                        visible: parent.ampel
                        anchors.centerIn: parent
                        width: 14; height: 14; radius: 7
                        readonly property color ton: parent.ampel ? F.d.ampel[[1, 2, 0][parent.index]] : "transparent"
                        color: w.active || knopfmaus.hovered ? (km.pressed ? Qt.darker(ton, 1.2) : ton) : Qt.alpha(F.text, .2)
                        border.width: 1; border.color: Qt.rgba(0, 0, 0, .12)
                    }
                    Z {
                        visible: !parent.ampel || knopfmaus.hovered
                        anchors.centerIn: parent
                        width: parent.ampel ? 11 : 16; height: width; strich: parent.ampel ? 3 : 1.7
                        zeichen: parent.art[0]
                        farbe: parent.ampel ? "#1c1c1e" : parent.index === 2 && km.containsMouse ? "white" : F.text
                    }
                    MouseArea { id: km; anchors.fill: parent; hoverEnabled: true; onClicked: index === 0 ? w.showMinimized() : index === 2 ? w.close() : w.gross ? w.showNormal() : w.showMaximized() }
                }
            }
        }
    }

    Inhalt {
        id: inhalt
        fenster: w
        blick: w.blick
        visible: !w.gast
        anchors { top: kopf.bottom; left: parent.left; right: parent.right; bottom: parent.bottom }
    }

    // ---- Ein Gast liegt als fremdes Fenster über dieser Fläche; zu sehen ist sie nur, bis er da ist.
    Item {
        visible: !!w.gast
        anchors.fill: inhalt
        Rectangle { anchors { fill: parent; margins: w.rand; topMargin: 0 } color: F.karte }
        Column {
            visible: !!w.gast && !w.gast.da
            anchors.centerIn: parent
            spacing: 14
            Z { anchors.horizontalCenter: parent.horizontalCenter; width: 52; height: 52; strich: 1.2; farbe: F.akzent; zeichen: w.gast && w.gast.art === "browser" ? "welt" : "terminal" }
            T { anchors.horizontalCenter: parent.horizontalCenter; text: w.gast ? w.gast.name + " kommt gleich …" : ""; color: F.neben }
        }
        DropArea { anchors.fill: parent; enabled: !!w.gast && w.gast.art === "terminal"; onDropped: d => { G.dateien(w.gast, d.urls); d.accept(Qt.CopyAction); } }
    }
    Reitermenue { id: menue; onZu: if (!w.gast) inhalt.fokus() }
    Window {        // der gezogene Reiter an der Maus
        id: fahne
        property alias text: fahnenwort.text
        flags: Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowTransparentForInput
        width: Math.min(230, fahnenwort.implicitWidth + 36); height: 34
        color: F.karte
        Rectangle { anchors.fill: parent; color: "transparent"; border.color: F.akzent }
        T { id: fahnenwort; anchors { fill: parent; leftMargin: 14; rightMargin: 14 } verticalAlignment: Text.AlignVCenter; font.weight: Font.DemiBold }
    }

    // ---- Rand: Lichtkante und Griffe zum Ziehen
    Rectangle {
        visible: !w.gross
        anchors.fill: parent
        color: "transparent"; radius: F.d.fensterecke; border.color: F.d.kante
    }
    Rectangle {
        visible: !w.gross && F.d.licht !== ""
        x: F.d.fensterecke; width: parent.width - 2 * x; height: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.alpha(F.d.licht || "white", 0) }
            GradientStop { position: .3; color: Qt.alpha(F.d.licht || "white", F.d.lichtdeckung) }
            GradientStop { position: 1; color: Qt.alpha(F.d.licht || "white", 0) }
        }
    }
    Repeater {
        model: w.gross ? [] : [Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge, Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge, Qt.RightEdge | Qt.BottomEdge]
        MouseArea {
            required property int modelData
            readonly property bool l: modelData & Qt.LeftEdge
            readonly property bool re: modelData & Qt.RightEdge
            readonly property bool o: modelData & Qt.TopEdge
            readonly property bool u: modelData & Qt.BottomEdge
            readonly property bool eck: (l || re) && (o || u)
            width: eck ? 12 : l || re ? 5 : w.width - 24
            height: eck ? 12 : o || u ? 5 : w.height - 24
            x: l ? 0 : re ? w.width - width : 12
            y: o ? 0 : u ? w.height - height : 12
            cursorShape: eck ? (l === o ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor) : l || re ? Qt.SizeHorCursor : Qt.SizeVerCursor
            onPressed: w.startSystemResize(modelData)
        }
    }
}
