import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import "Tipps.js" as Tipps
import "Lupe.js" as Lupe

Item {
    id: leiste
    required property var lage         // Platz, Form und Bildschirm dieser Leiste, siehe leisten.py
    readonly property int nr: lage.nr
    readonly property bool zweit: lage.teil === "zweit"      // die schmale zweite Leiste: Name des Programms, Infobereich, Netz, Uhr
    readonly property bool geteilt: w.zweitleiste !== "aus"  // Was dort steht, fehlt in der ersten.
    readonly property bool rechnet: w.leistenlaenge === "inhalt" && !zweit       // Die Leiste ist nur so lang wie ihr Inhalt.
    property var vorschau: null
    readonly property var skin: K.skin
    readonly property var l: skin.leiste
    readonly property var a: skin.ablage
    readonly property var w: skin.werte
    readonly property bool hochkant: lage.seite === "links" || lage.seite === "rechts"
    readonly property int dicke: hochkant ? kasten.width : kasten.height
    readonly property int dauer: Thema.dauer
    // Solange „Erste Schritte“ oder der Rundgang etwas erklärt, schweigt der Lerntipp: eine Stimme zur Zeit.
    property bool still: false
    readonly property var tipps: K.tippsAn ? Tipps.passende(K.gelernt, K.fensterzahl, Werk.tasten, R.werte["fenster.ordnen"]) : []
    // Reicht der Platz nicht, werden zuerst die Texte der Ablage kürzer.
    readonly property bool eng: kasten.width < 1500
    // Nur wer die Leiste schweben lässt, hat ringsum einen Spalt. Er gehört zum nächsten Knopf.
    property Item ziel: null           // Knopf des aktiven Programms
    readonly property var spalt: lage.spalt

    readonly property bool frei: lage.schwebend
    readonly property bool guss: w.knopfform === "durchgehend" && !frei
    readonly property bool inseln: w.knopfform === "inseln"
    readonly property real fuge: w.trennlinien / 100 * .42
    // Kennbuchstabe der Bildschirmseite, aus der die Knöpfe herauswachsen; bei schwebender Leiste stehen sie frei.
    readonly property string fest: frei || inseln ? "" : ({ unten: "u", oben: "o", links: "l", rechts: "r" })[lage.seite]
    // Rundung an den freien Enden einer Leiste, die kürzer ist als ihre Kante
    readonly property real endecke: frei || lage.teilweise ? Math.min(l.radius, kasten.height / 2, kasten.width / 2) : 0
    readonly property int endluft: Math.round(Math.min(endecke / 3, 12))
    readonly property int ecke: guss ? 0 : inseln ? Math.max(6, Math.min(skin.symbole.radius, 12)) : Math.min(skin.symbole.radius, 12)

    // ---- Leiste versteckt sich (Experten): Sie fährt aus dem Bild und lässt nur einen schmalen Streifen für die Maus übrig.
    property bool drauf: false
    readonly property bool gebraucht: !w.verstecken || zweit || w.versteckwann !== "immer" && !K.bedeckteLeisten.includes(nr) || lange || K.modus !== "" || K.winGehalten || (vorschau !== null && vorschau.visible)
    property bool zu: false
    onGebrauchtChanged: if (gebraucht) { gleich.stop(); zu = false; } else gleich.restart()
    // Ist sie versteckt, darf die Maus erst eine Weile am Rand stehen; ist sie da, hält jede Berührung sie fest.
    property bool lange: false
    onDraufChanged: if (!drauf) { wecker.stop(); lange = false; } else if (!zu || w.zeigwarten === 0) lange = true; else wecker.restart()
    Timer { id: wecker; interval: leiste.w.zeigwarten; onTriggered: leiste.lange = true }
    onZuChanged: K.leisteZu(nr, zu)
    Timer { id: gleich; interval: leiste.w.versteckwarten; onTriggered: leiste.zu = true }
    property real raus: zu ? (hochkant ? width : height) : 0
    Behavior on raus { NumberAnimation { duration: leiste.dauer * 1.4; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
    transform: Translate {
        x: leiste.lage.seite === "links" ? -leiste.raus : leiste.lage.seite === "rechts" ? leiste.raus : 0
        y: leiste.lage.seite === "unten" ? leiste.raus : leiste.lage.seite === "oben" ? -leiste.raus : 0
    }

    // ---- Bausteine: was in dieser Leiste steht und in welcher Reihenfolge. Jeder bekommt einen Block von Rasterplätzen.
    // Was in der zweiten steht, entfällt in der ersten; nur Lücken und Striche darf es in beiden geben.
    readonly property var drueben: geteilt && !zweit ? w.zweitinhalt.split(",") : []
    readonly property string inhaltstext: (zweit ? w.zweitinhalt : w.inhalt).split(",").filter(k => k === "luft" || k === "trenner" || !drueben.includes(k)).join(",")
    readonly property var inhalt: inhaltstext ? inhaltstext.split(",") : []
    readonly property int block: 200
    readonly property var knoepfe: ({
        ueberblick: { zeichen: "stapel", name: "Alle Fenster zeigen", tun: "ueberblick" }, schreibtisch: { zeichen: "monitor", name: "Schreibtisch zeigen", tun: "schreibtisch" },
        dateien: { zeichen: "ordner", name: "Meine Dateien", tun: "dateien" }, terminal: { zeichen: "terminal", name: "Terminal", tun: "terminal" },
        foto: { zeichen: "kamera", name: "Bildschirmfoto von einem Bereich", tun: "ausschnitt" }, zeichen: { zeichen: "smiley", name: "Smileys und Zeichen", tun: "zeichen" },
        einstellungen: { zeichen: "zahnrad", name: "Einstellungen", tun: "einstellungen" }, skins: { zeichen: "pinsel", name: "Skins", tun: "skins" },
        sperren: { zeichen: "schloss", name: "Bildschirm sperren", tun: "sperren" }, ausschalten: { zeichen: "aus", name: "Ausschalten", tun: "ausschalten" } })
    function hat(name) { return inhalt.includes(name); }
    // Steht der Startknopf vorn, gehört ihm die Ecke; bei senkrechter Leiste liegt sie unten.
    readonly property bool startecke: inhalt[0] === "start"
    function platz(name) { return 4 + (hochkant && startecke && name === "start" ? (inhalt.length + 1) * block : Math.max(0, inhalt.indexOf(name)) * block); }
    // Aufnahme, KI, Spielmodus und die Zeit eines Kindes melden sich, solange sie laufen, vor dem Infobereich, dem Netz oder der Uhr, je nachdem, was da ist.
    readonly property string meldeort: ["info", "lage", "uhr"].find(hat) || ""
    readonly property bool meldet: meldeort !== "" || !zweit && !["info", "lage", "uhr"].some(k => drueben.includes(k))
    readonly property int meldeplatz: meldeort ? platz(meldeort) - 4 : inhalt.length * block + 5
    // Akkus von Maus, Tastatur und Kopfhörern stehen direkt vor dem Netz, sonst vor der Uhr oder nach den kleinen Symbolen; bei zwei Leisten nur in einer.
    readonly property string zubehoerort: hierErst(["lage", "uhr", "info"])
    // Der Knopf für die Widgets am Rand steht direkt vor der Uhr.
    readonly property string randort: hierErst(["uhr", "lage", "info"])
    function hierErst(teile) { const k = teile.find(k => hat(k) || drueben.includes(k) || zweit && w.inhalt.split(",").includes(k)); return k && hat(k) ? k : ""; }
    function spalte(n) { return hochkant ? 0 : n; }
    function zeile(n) { return hochkant ? n : 0; }
    readonly property real wuchs: hochkant ? 1 : Math.max(1, Math.min(Thema.mass, (dicke - 8) / 38))      // „Schrift und Knöpfe größer“, soweit zwei Zeilen Platz haben
    readonly property bool dehnbar: hat("tipp") || hat("luft")
    readonly property bool mittig: w.ausrichtung !== "links" && hat("programme")
    readonly property color akzenttext: Qt.colorEqual(l.akzent, "black") || (.299 * Qt.color(l.akzent).r + .587 * Qt.color(l.akzent).g + .114 * Qt.color(l.akzent).b) < .5 ? "#ffffff" : "#101418"

    // ---- Lupe: Sie öffnet und schließt sich weich, sobald die Maus bei den Programmen ist.
    property real zeigerort: 0
    property var lupenrand: [0, 0, 0, 0]
    property int lupenluft: 0       // Platz an beiden Enden, damit die Bilder auseinanderrücken können
    readonly property real mausort: hochkant ? maus.point.position.y - raster.y : maus.point.position.x - raster.x
    readonly property bool lupenmaus: w.mauseffekt === "lupe" && maus.hovered && K.modus === "" && mausort > lupenrand[2] && mausort < lupenrand[3]
    onMausortChanged: if (lupenmaus) zeigerort = mausort
    property real lupenkraft: lupenmaus ? 1 : 0
    onLupenmausChanged: if (lupenmaus) zeigerort = mausort
    Behavior on lupenkraft { NumberAnimation { duration: leiste.dauer; easing.type: Easing.OutQuad } }

    // ---- Viele offene Programme: Was nicht mehr passt, wandert hinter den Knopf „Mehr“. Start, Infobereich und Uhr bleiben immer stehen.
    property int passen: 999
    property real vorlauf: 0        // Lücke vor den Programmen, wenn sie genau in der Mitte stehen sollen
    function messe() {
        const lang = hochkant ? raster.height : raster.width, luft = hochkant ? raster.rowSpacing : raster.columnSpacing;
        let rest = lang + luft, davor = 0, knoepfe = [], fenster = 0;
        for (let i = 0; i < raster.children.length; i++) {     // mit "of" kann Qt 6.4 diese Liste nicht durchgehen
            const k = raster.children[i];
            if (k.istProgramm) { knoepfe.push(k); fenster += Math.max(1, k.model.fenster.length); }
            else if (k.dehnt && k.visible) rest -= luft;
            else if (k.visible && k !== mehr && k.implicitWidth !== undefined) {
                const p = hochkant ? k.Layout.preferredHeight : k.Layout.preferredWidth, eigen = hochkant ? k.implicitHeight : k.implicitWidth;
                const platz = (p >= 0 ? p : eigen) + luft + (hochkant ? k.Layout.topMargin + k.Layout.bottomMargin : k.Layout.leftMargin + k.Layout.rightMargin);
                rest -= platz;
                if ((hochkant ? k.Layout.row : k.Layout.column) < leiste.platz("programme")) davor += platz;
            }
        }
        const gross = knoepfe.map(k => k.laenge + luft);
        const alle = gross.reduce((a, b) => a + b, 0);
        if (w.gruppieren === "voll" && knoepfe.length && nr === 0) {     // Bei mehreren Bildschirmen entscheidet die erste Leiste für alle.
            const einer = Math.max(...knoepfe.map(k => k.einzeln)) + luft;
            K.leisteEng(alle + (fenster - knoepfe.length) * einer > rest);
        }
        vorlauf = w.ausrichtung === "genau" && !rechnet ? Math.max(0, Math.min(rest - alle, (lang - alle) / 2 - davor)) : 0;
        Qt.callLater(miss_lupe);
        if (rechnet && geordnet) {
            const raender = hochkant ? raster.anchors.topMargin + raster.anchors.bottomMargin : raster.anchors.leftMargin + raster.anchors.rightMargin;
            K.leisteLang(nr, Math.ceil(lang - rest + alle + raender + (mitte.visible ? mitte.mindestens : 0)));
        }
        if (alle <= rest) { passen = 999; return; }
        let n = 0, summe = mehr.laenge + luft;
        while (n < gross.length && summe + gross[n] <= rest) summe += gross[n++];
        passen = n;
        suche_ziel();
    }
    // Zwischen welchen Rändern dürfen die Bilder unter der Lupe rücken, und wo beginnt sie zu wirken?
    function miss_lupe() {
        let von = 1e6, bis = -1e6;
        for (let i = 0; i < raster.children.length; i++) {
            const k = raster.children[i];
            if (!k.unterLupe || !k.visible) continue;
            von = Math.min(von, hochkant ? k.y : k.x);
            bis = Math.max(bis, hochkant ? k.y + k.height : k.x + k.width);
        }
        const s = reihe.count ? reihe.itemAt(0) : null;
        lupenluft = s && w.mauseffekt === "lupe" ? Lupe.luft(s.knopfmass, s.bildmass, w.lupenweite, w.lupenstaerke / 100) : 0;
        lupenrand = [von - lupenluft, bis + lupenluft, von, bis];
    }
    // Mit gedrückter Maus ein Programm an einen anderen Platz ziehen
    function ziehe(s, x, y) {
        const p = s.mapToItem(raster, x, y);
        for (let i = 0; i < reihe.count; i++) {
            const n = reihe.itemAt(i);
            if (!n || n === s || !n.visible) continue;
            const m = hochkant ? n.y + n.height / 2 : n.x + n.width / 2, wo = hochkant ? p.y : p.x;
            const drueber = hochkant ? p.y > n.y && p.y < n.y + n.height : p.x > n.x && p.x < n.x + n.width;
            if (drueber && (i > s.index ? wo > m : wo < m)) { K.setzeAn(s.model.prog, i); return; }
        }
    }
    // Eine Uhr statt Qt.callLater: Sie endet mit der Leiste, wenn ein Bildschirm wegfällt.
    Timer { id: messuhr; interval: 0; onTriggered: leiste.messe() }
    // Endet ein Programm, kennt das Raster dessen Knopf noch, bis es sich neu geordnet hat. Bekäme es vorher eine neue Größe,
    // griffe Qt auf den gelöschten Knopf zu und die Oberfläche stürzte ab. Darum meldet die Leiste ihre Länge erst danach.
    property bool geordnet: true
    Timer { id: ordnung; interval: 300; onTriggered: { leiste.geordnet = true; leiste.messe(); } }
    function neueWunschlaenge() { geordnet = true; messeGleich(); }
    function messeGleich() { messuhr.restart(); }
    onPassenChanged: Qt.callLater(suche_ziel)

    // Der Knopf, zu dem eine Klappe gehört, als Rechteck auf dem Bildschirm; null, wenn er in dieser Leiste nicht steht.
    function anker(modus) {
        const k = ({ start: start, schnell: lagebild, zeit: uhr })[modus];
        if (!k || !k.visible) return null;
        const p = k.mapToGlobal(0, 0);
        return Qt.rect(p.x, p.y, k.width, k.height);
    }

    function suche_ziel() {
        let neu = null;
        for (let i = 0; i < reihe.count; i++) {
            const s = reihe.itemAt(i);
            if (s && s.aktiv) neu = s.visible ? s : mehr;
        }
        ziel = neu;
    }

    // Schatten, Milchglas, Farbe und Lichtkante in einem Bild
    Image {
        anchors.fill: parent
        source: leiste.lage.bild > 0 ? "image://rastona/leiste/" + leiste.nr + "/" + leiste.lage.bild : ""
        cache: false
    }

    Item {
        id: kasten
        x: leiste.lage.kasten.x
        y: leiste.lage.kasten.y
        width: leiste.lage.kasten.width
        height: leiste.lage.kasten.height

        // ------------------------------------------------ Lichtschein unter der Maus
        HoverHandler { id: maus }
        Shape {
            id: schein
            anchors.fill: parent
            anchors.margins: leiste.frei ? 2 : 0
            visible: opacity > 0
            opacity: maus.hovered && leiste.w.mausglanz > 0 ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: leiste.dauer; easing.type: Easing.InOutQuad } }
            ShapePath {
                strokeWidth: -1
                fillGradient: RadialGradient {
                    centerX: leiste.hochkant ? schein.width / 2 : maus.point.position.x
                    centerY: leiste.hochkant ? maus.point.position.y : schein.height * .2
                    focalX: centerX; focalY: centerY
                    centerRadius: leiste.w.mausgroesse
                    GradientStop { position: 0; color: Qt.alpha(leiste.w.mausfarbe, leiste.w.mausglanz / 100) }
                    GradientStop { position: 1; color: Qt.alpha(leiste.w.mausfarbe, 0) }
                }
                // Gleiche Rundung wie die Leiste, damit der Schein nicht über die Ecken läuft
                startX: schein.ecke; startY: 0
                PathLine { x: schein.width - schein.ecke; y: 0 }
                PathArc { x: schein.width; y: schein.ecke; radiusX: schein.ecke; radiusY: schein.ecke }
                PathLine { x: schein.width; y: schein.height - schein.ecke }
                PathArc { x: schein.width - schein.ecke; y: schein.height; radiusX: schein.ecke; radiusY: schein.ecke }
                PathLine { x: schein.ecke; y: schein.height }
                PathArc { x: 0; y: schein.height - schein.ecke; radiusX: schein.ecke; radiusY: schein.ecke }
                PathLine { x: 0; y: schein.ecke }
                PathArc { x: schein.ecke; y: 0; radiusX: schein.ecke; radiusY: schein.ecke }
            }
            readonly property real ecke: Math.max(0, leiste.endecke - (leiste.frei ? 2 : 0))
        }

        MouseArea {
            id: flaeche
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
            // An einer freien Stelle angefasst, lässt sich die ganze Leiste an eine andere Kante ziehen.
            property point los
            property bool zieht: false
            preventStealing: true
            function ziehe(e, fertig) { const p = mapToGlobal(e.x, e.y); K.leisteZiehen(leiste.nr, p.x, p.y, fertig); }
            onPressed: e => { los = Qt.point(e.x, e.y); zieht = false; }
            onPositionChanged: e => {
                if (!leiste.w.leisteziehen || !(pressedButtons & Qt.LeftButton)) return;
                if (Math.hypot(e.x - los.x, e.y - los.y) > 40) zieht = true;
                if (zieht) ziehe(e, false);
            }
            onReleased: e => { if (zieht) ziehe(e, true); }
            onCanceled: { zieht = false; K.zeigeKeineKante(); }
            Rad { id: rad }
            onWheel: e => { const n = rad.rasten(e); if (n) K.rad(leiste.w.mausrad, n); }
            onDoubleClicked: e => { if (e.button === Qt.LeftButton && leiste.w.doppelklick !== "nichts") K.tue(leiste.w.doppelklick); }
            onClicked: e => {
                if (zieht) { zieht = false; return; }
                K.klappe_zu();
                if (e.button === Qt.MiddleButton && leiste.w.mittefrei !== "nichts") K.tue(leiste.w.mittefrei);
                if (e.button === Qt.RightButton) {
                    const p = mapToGlobal(e.x, e.y);
                    K.menueGezeigt({ zeilen: [
                        { name: "Leiste einrichten …", bild: "regler", tun: () => K.zeigeAnpassen("Leiste: Inhalt") },
                        { name: "Skin wählen …", bild: "pinsel", tun: "skins" },
                        { name: "Platz der Leiste", bild: "fenster", unter: Object.entries({ unten: "Unten", oben: "Oben", links: "Links", rechts: "Rechts" }).map(([k, name]) => (
                            { name: name, haken: leiste.lage.seite === k, tun: () => K.anpassen(leiste.zweit ? "zweitleiste" : "seite", k) })).concat([
                            { trenner: true },
                            { name: "Mit der Maus verschieben", haken: leiste.w.leisteziehen, tun: () => K.anpassen("leisteziehen", !leiste.w.leisteziehen) }]) },
                        { name: "Setups …", bild: "stapel", tun: "setups" },
                        { name: "Tastaturkarte", bild: "tastatur", tun: "karte" },
                        { name: "Trick-Sammlung", bild: "stern", tun: "tricks" },
                        { trenner: true },
                        { name: "Lerntipps zeigen", bild: "tipp", haken: K.tippsAn, tun: () => K.tippsAn = !K.tippsAn },
                        { name: "Alle Lerntipps noch einmal", bild: "neustart", tun: () => { K.gelernt = []; K.tippsAn = true; } }
                    ] }, p.x, p.y);
                }
            }
        }

        // Das Licht unter dem aktiven Programm: Es gleitet zum nächsten, statt zu springen.
        Item {
            id: gleiter
            readonly property Item ziel: leiste.ziel
            readonly property var y_: leiste.skin.symbole
            readonly property bool glanz: y_.form === "glanz"
            property color ton: ziel ? ziel.ton : leiste.l.akzent
            Behavior on ton { ColorAnimation { duration: leiste.dauer; easing.type: Easing.InOutQuad } }
            visible: leiste.guss && opacity > 0
            opacity: ziel ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: leiste.dauer; easing.type: Easing.InOutQuad } }
            property bool da: false
            x: ziel ? raster.x + ziel.x : 0
            y: ziel ? raster.y + ziel.y : 0
            width: ziel ? ziel.width : 0
            height: ziel ? ziel.height : 0
            onZielChanged: Qt.callLater(() => da = ziel !== null)
            Behavior on x { enabled: gleiter.da; NumberAnimation { duration: leiste.dauer * 1.4; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
            Behavior on y { enabled: gleiter.da; NumberAnimation { duration: leiste.dauer * 1.4; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
            Behavior on width { enabled: gleiter.da; NumberAnimation { duration: leiste.dauer; easing.type: Easing.InOutQuad } }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    orientation: leiste.hochkant ? Gradient.Horizontal : Gradient.Vertical
                    GradientStop { position: leiste.lage.seite === "oben" || leiste.lage.seite === "links" ? 1 : 0
                                   color: gleiter.glanz ? Qt.alpha(Qt.lighter(gleiter.ton, 1.5), .30) : Qt.alpha(gleiter.y_.feld || leiste.l.text, gleiter.y_.feld ? Math.max(.12, Qt.color(gleiter.y_.feld).a * .75) : .12) }
                    GradientStop { position: leiste.lage.seite === "oben" || leiste.lage.seite === "links" ? 0 : 1
                                   color: gleiter.glanz ? Qt.alpha(gleiter.ton, .62) : Qt.tint(gleiter.y_.feld || "transparent", Qt.alpha(leiste.l.akzent, .22)) }
                }
            }
            Rectangle { visible: gleiter.glanz && leiste.lage.seite === "unten"; width: parent.width; height: 1.5; color: Qt.alpha("#ffffff", .9) }
            Rectangle {
                visible: leiste.w.anzeige === "strich" || leiste.w.anzeige === "feld"
                readonly property int d: 4
                color: gleiter.glanz ? "#ffffff" : leiste.l.akzent
                width: leiste.hochkant ? d : parent.width
                height: leiste.hochkant ? parent.height : d
                x: leiste.lage.seite === "rechts" ? parent.width - d : 0
                y: leiste.lage.seite === "unten" ? parent.height - d : 0
            }
        }

        GridLayout {
            id: raster
            readonly property Item leiste: kasten.parent     // Bausteine mit eigener Eigenschaft „leiste“ kämen sonst nicht an sie heran
            onWidthChanged: leiste.messeGleich()
            onHeightChanged: leiste.messeGleich()
            onImplicitWidthChanged: leiste.neueWunschlaenge()
            onImplicitHeightChanged: leiste.neueWunschlaenge()
            anchors.fill: parent
            readonly property bool amEnde: leiste.lage.rand.includes(leiste.hochkant ? "u" : "r") && !leiste.frei
            anchors.leftMargin: leiste.hochkant || leiste.startecke || leiste.lage.rand.includes("l") && !leiste.frei ? 0 : leiste.endluft
            anchors.rightMargin: leiste.hochkant || amEnde ? 0 : leiste.endluft
            anchors.topMargin: !leiste.hochkant ? 0 : leiste.frei ? Math.max(8, leiste.endluft) : leiste.lage.rand.includes("o") ? 0 : leiste.endluft
            anchors.bottomMargin: !leiste.hochkant || leiste.startecke || amEnde ? 0 : leiste.endluft
            rowSpacing: leiste.hochkant ? (leiste.guss ? 0 : 4) + leiste.w.knopfabstand : 0
            columnSpacing: leiste.w.knopfabstand + (leiste.guss ? 0 : leiste.skin.symbole.form === "glanz" ? 5 : 2)

            // ------------------------------------------------ Startknopf: Er füllt die Ecke des Bildschirms ganz aus.
            Item {
                id: start
                readonly property var feld: leiste.skin.startfeld
                readonly property bool wach: startmaus.containsMouse || K.modus === "start"
                visible: leiste.hat("start")
                Layout.column: leiste.spalte(leiste.platz("start"))
                Layout.row: leiste.zeile(leiste.platz("start"))
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : Math.round(Math.max(leiste.dicke * 1.12, 52) * leiste.w.startbreite / 100) + (startwort.visible ? startwort.implicitWidth + 8 : 0)
                Layout.preferredHeight: leiste.hochkant ? Math.round(72 * leiste.w.startbreite / 100) : leiste.dicke
                Layout.rightMargin: leiste.hochkant || leiste.guss || !leiste.startecke ? 0 : Math.max(0, 6 - raster.columnSpacing)
                readonly property bool ecke: leiste.startecke
                // An einem freien Ende der Leiste folgt der Knopf ihrer Rundung.
                readonly property bool rund: ecke && leiste.lage.teilweise && !leiste.lage.rand.includes(leiste.hochkant ? "u" : "l")
                Accessible.role: Accessible.Button
                Accessible.name: "Start"
                Accessible.onPressAction: K.zeige("start")
                Lasche {
                    anchors.fill: parent
                    anchors.margins: leiste.fest === "" ? 6 : 0
                    fest: leiste.fest === "" || !start.ecke ? leiste.fest : start.rund ? leiste.fest + (leiste.hochkant ? "o" : "r") : (leiste.lage.seite === "rechts" ? "r" : "l") + (leiste.lage.seite === "oben" ? "o" : "u")
                    ecke: start.rund ? leiste.endecke : leiste.guss ? 0 : leiste.frei ? Math.max(leiste.ecke, leiste.l.radius - 6) : leiste.inseln ? leiste.ecke : start.feld.ecke
                    verlauf: Gradient {
                        GradientStop { position: 0; color: Qt.lighter(start.feld.fuellung[0], startmaus.pressed ? .92 : start.wach ? 1.14 : 1) }
                        GradientStop { position: 1; color: Qt.lighter(start.feld.fuellung[start.feld.fuellung.length - 1], startmaus.pressed ? .92 : start.wach ? 1.14 : 1) }
                    }
                    rand: leiste.l.lichtkante || "transparent"
                    randbreite: leiste.l.lichtkante && !leiste.guss ? 1 : 0
                }
                // Glanz auf der oberen Hälfte, wie auf dickem Glas
                Rectangle {
                    visible: leiste.guss && !start.rund
                    width: parent.width
                    height: Math.round(parent.height * .48)
                    gradient: Gradient {
                        GradientStop { position: 0; color: Qt.rgba(1, 1, 1, .20) }
                        GradientStop { position: 1; color: Qt.rgba(1, 1, 1, .05) }
                    }
                }
                Rectangle { visible: leiste.guss && !start.rund && !!leiste.l.lichtkante; width: parent.width; height: 1.5; color: leiste.l.lichtkante || "transparent" }
                Schrift {
                    id: startwort
                    visible: leiste.w.starttext && !leiste.hochkant
                    anchors { verticalCenter: parent.verticalCenter; left: startbild.right; leftMargin: 10 }
                    text: "Start"
                    color: leiste.skin.startknopf[0]
                    font.pixelSize: Math.round(16 * Thema.mass)
                    font.weight: Font.Bold
                }
                Bild {
                    id: startbild
                    anchors.centerIn: parent
                    anchors.horizontalCenterOffset: startwort.visible ? -Math.round(startwort.implicitWidth / 2 + 5) : 0
                    width: Math.min(Math.round(leiste.dicke * .5), 34)
                    height: width
                    scale: startmaus.pressed ? .92 : start.wach ? 1.08 : 1
                    Behavior on scale { NumberAnimation { duration: leiste.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
                    source: "image://rastona/start/" + hex(leiste.skin.startknopf[0]) + "/" + hex(leiste.skin.startknopf[1]) + "/" + leiste.w.startzeichen
                }
                MouseArea {
                    id: startmaus
                    anchors.fill: parent
                    anchors.leftMargin: leiste.lage.seite === "rechts" || !start.ecke && !leiste.hochkant ? 0 : -leiste.spalt.links
                    anchors.rightMargin: leiste.lage.seite === "rechts" ? -leiste.spalt.rechts : 0
                    anchors.topMargin: leiste.lage.seite === "oben" ? -leiste.spalt.oben : 0
                    anchors.bottomMargin: leiste.lage.seite === "oben" || !start.ecke && leiste.hochkant ? 0 : -leiste.spalt.unten
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    onClicked: e => e.button === Qt.RightButton ? K.tue("schnellmenue") : K.zeige("start")
                }
                Hinweis { wo: start; zeigen: startmaus.containsMouse && K.modus === ""; text: "Start" }
            }

            // Ab Werk ganz am anderen Ende, wie in Windows: ein schmaler Streifen, der den Schreibtisch zeigt.
            Item {
                id: zeigt
                visible: !leiste.hochkant && leiste.w.schreibtischstreifen && leiste.hat("streifen") && (leiste.lage.rand.includes("r") || leiste.inhalt[leiste.inhalt.length - 1] !== "streifen")
                Layout.column: leiste.platz("streifen")
                Layout.row: 0
                Layout.preferredWidth: 9
                Layout.fillHeight: true
                Accessible.role: Accessible.Button
                Accessible.name: "Schreibtisch zeigen"
                Accessible.onPressAction: K.tue("schreibtisch")
                Fuge { visible: !leiste.frei; farbe: leiste.l.text; staerke: Math.max(leiste.fuge, .2) }
                Rectangle { visible: !leiste.frei; anchors.fill: parent; color: Qt.alpha(leiste.l.text, zeigtmaus.containsMouse ? .22 : 0) }
                MouseArea {
                    id: zeigtmaus
                    anchors.fill: parent
                    anchors.rightMargin: leiste.inhalt[leiste.inhalt.length - 1] === "streifen" ? -leiste.spalt.rechts : 0
                    anchors.topMargin: -leiste.spalt.oben
                    anchors.bottomMargin: -leiste.spalt.unten
                    hoverEnabled: true
                    onClicked: { K.klappe_zu(); K.tue("schreibtisch"); }
                }
                Hinweis { wo: zeigt; zeigen: zeigtmaus.containsMouse; text: "Schreibtisch zeigen" }
            }

            Suche {
                visible: leiste.l.suche !== "keine" && !leiste.hochkant && leiste.hat("suche")
                Layout.column: leiste.spalte(leiste.platz("suche"))
                Layout.row: leiste.zeile(leiste.platz("suche"))
                skin: leiste.skin
                fest: leiste.fest
                Layout.fillHeight: true
            }

            // ------------------------------------------------ Lücken und Striche
            Item {      // rückt die Programme in die Mitte
                readonly property bool dehnt: true
                readonly property bool frei: leiste.w.ausrichtung === "mitte"
                visible: leiste.mittig
                Layout.column: leiste.spalte(leiste.platz("programme"))
                Layout.row: leiste.zeile(leiste.platz("programme"))
                Layout.fillWidth: !leiste.hochkant && frei
                Layout.fillHeight: leiste.hochkant && frei
                Layout.preferredWidth: leiste.hochkant ? 0 : leiste.vorlauf
                Layout.preferredHeight: leiste.hochkant ? leiste.vorlauf : 0
            }
            Item {      // Steht nirgends freier Platz, liegt er am Ende. Sonst zöge das Raster alles auseinander.
                readonly property bool dehnt: true
                visible: !leiste.dehnbar
                Layout.column: leiste.spalte(leiste.inhalt.length * leiste.block)
                Layout.row: leiste.zeile(leiste.inhalt.length * leiste.block)
                Layout.fillWidth: !leiste.hochkant
                Layout.fillHeight: leiste.hochkant
            }
            Repeater {
                model: leiste.inhalt.map((art, i) => ({ art: art, ort: 2 + i * leiste.block })).filter(b => b.art === "luft" || b.art === "trenner")
                Item {
                    id: luecke
                    required property var modelData
                    readonly property bool dehnt: modelData.art === "luft"
                    Layout.column: leiste.spalte(modelData.ort)
                    Layout.row: leiste.zeile(modelData.ort)
                    Layout.fillWidth: dehnt && !leiste.hochkant
                    Layout.fillHeight: dehnt && leiste.hochkant
                    Layout.preferredWidth: leiste.hochkant ? leiste.dicke : dehnt ? 0 : 13
                    Layout.preferredHeight: leiste.hochkant ? (dehnt ? 0 : 13) : leiste.dicke
                    Rectangle {
                        visible: !luecke.dehnt
                        anchors.centerIn: parent
                        width: leiste.hochkant ? parent.width * .6 : 1
                        height: leiste.hochkant ? 1 : parent.height * .6
                        color: Qt.alpha(leiste.l.text, .4)
                    }
                }
            }
            Repeater {
                model: leiste.inhalt.filter(k => k in leiste.knoepfe)
                Leistenknopf {
                    required property string modelData
                    readonly property var b: leiste.knoepfe[modelData]
                    leiste: raster.leiste
                    zeichen: b.zeichen; name: b.name; tun: b.tun
                    gedrueckt: K.modus === b.tun
                    Layout.column: leiste.spalte(leiste.platz(modelData))
                    Layout.row: leiste.zeile(leiste.platz(modelData))
                }
            }
            Repeater {
                model: leiste.hat("musik") ? [["liedzurueck", "Voriges Lied", "medien-Previous"], ["spielpause", "Musik anhalten und weiter", "medien-PlayPause"], ["liedvor", "Nächstes Lied", "medien-Next"]] : []
                Leistenknopf {
                    required property var modelData
                    required property int index
                    leiste: raster.leiste
                    breite: 32
                    zeichen: modelData[0]; name: modelData[1]; tun: modelData[2]
                    Layout.column: leiste.spalte(leiste.platz("musik") + index)
                    Layout.row: leiste.zeile(leiste.platz("musik") + index)
                }
            }
            Flaechen {
                visible: leiste.hat("flaechen")
                leiste: raster.leiste
                Layout.column: leiste.spalte(leiste.platz("flaechen"))
                Layout.row: leiste.zeile(leiste.platz("flaechen"))
            }
            Papierkorb {
                id: papierkorb
                readonly property bool unterLupe: true
                visible: leiste.hat("papierkorb")
                leiste: raster.leiste
                zeigerort: leiste.zeigerort
                kraft: leiste.lupenkraft
                lupenrand: leiste.lupenrand
                onVisibleChanged: leiste.messeGleich()
                Layout.column: leiste.spalte(leiste.platz("papierkorb"))
                Layout.row: leiste.zeile(leiste.platz("papierkorb"))
            }
            Repeater {
                model: ["programmname", "fenstertitel"].filter(leiste.hat)
                Schrift {
                    required property string modelData
                    visible: !leiste.hochkant && text !== ""
                    text: modelData === "programmname" ? K.vorn : K.vorntitel
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: leiste.l.text
                    font.pixelSize: Math.round(14 * Thema.mass)
                    font.weight: modelData === "programmname" ? Font.DemiBold : Font.Normal
                    leftPadding: 12; rightPadding: 12
                    Layout.preferredWidth: Math.min(implicitWidth, 420)
                    Layout.column: leiste.spalte(leiste.platz(modelData))
                    Layout.row: leiste.zeile(leiste.platz(modelData))
                }
            }

            Repeater {
                model: leiste.lupenluft > 0 && leiste.hat("programme") ? 2 : 0
                Item {
                    required property int index
                    readonly property var orte: leiste.hat("papierkorb") ? [leiste.platz("programme"), leiste.platz("papierkorb")] : [leiste.platz("programme")]
                    readonly property int ort: index === 0 ? Math.min(...orte) - 1 : Math.max(...orte) + leiste.block - 3
                    Layout.column: leiste.spalte(ort)
                    Layout.row: leiste.zeile(ort)
                    Layout.preferredWidth: leiste.hochkant ? 1 : leiste.lupenluft
                    Layout.preferredHeight: leiste.hochkant ? leiste.lupenluft : 1
                }
            }
            // ------------------------------------------------ Programme
            Repeater {
                id: reihe
                model: leiste.hat("programme") ? K.leiste : 0
                onCountChanged: { leiste.geordnet = false; ordnung.restart(); leiste.messeGleich(); }
                delegate: Symbol {
                    readonly property bool unterLupe: true
                    visible: index < leiste.passen && leiste.hat("programme")
                    Layout.column: leiste.spalte(leiste.platz("programme") + 1 + index)
                    Layout.row: leiste.zeile(leiste.platz("programme") + 1 + index)
                    seite: leiste.lage.seite
                    zeigerort: leiste.zeigerort
                    kraft: leiste.lupenkraft
                    lupenrand: leiste.lupenrand
                    vorschaufenster: leiste.vorschau
                    onLaengeChanged: leiste.messeGleich()
                    onGezogen: (x, y) => leiste.ziehe(this, x, y)
                    skin: leiste.skin
                    hochkant: leiste.hochkant
                    dicke: leiste.dicke
                    spalt: leiste.spalt
                    fest: leiste.fest
                    nummeriert: K.winGehalten
                    guss: leiste.guss
                    fuge: leiste.fuge
                    vorschau: leiste.w.vorschau ? leiste.vorschau : null
                    onAktivChanged: leiste.suche_ziel()
                    Component.onCompleted: leiste.suche_ziel()
                    Component.onDestruction: if (leiste.ziel === this) leiste.ziel = null
                    onDruecken: K.druecke(index)
                }
            }

            Item {
                id: mehr
                readonly property int laenge: leiste.hochkant ? 34 : 40
                readonly property color ton: leiste.l.akzent
                visible: leiste.passen < reihe.count && leiste.hat("programme")
                Layout.column: leiste.spalte(leiste.platz("programme") + leiste.block - 4)
                Layout.row: leiste.zeile(leiste.platz("programme") + leiste.block - 4)
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : laenge
                Layout.preferredHeight: leiste.hochkant ? laenge : leiste.dicke
                Accessible.role: Accessible.Button
                Accessible.name: "Weitere offene Programme"
                Accessible.onPressAction: zeigeAlle()
                function zeigeAlle() {
                    const p = mapToGlobal(0, 0), z = [];
                    for (let i = leiste.passen; i < reihe.count; i++) {
                        const m = K.leiste.get(i);
                        z.push({ name: m.titel || m.name, symbol: m.bild, tun: () => K.druecke(i) });
                    }
                    K.menueGezeigt({ zeilen: z }, p.x, p.y);
                }
                Lasche {
                    anchors.fill: parent
                    fest: leiste.fest
                    ecke: leiste.ecke
                    anchors.margins: leiste.fest ? 0 : 5
                    farbe: Qt.alpha(leiste.l.text, mehrmaus.containsMouse ? .13 : 0)
                }
                Column {
                    anchors.centerIn: parent
                    Bild { anchors.horizontalCenter: parent.horizontalCenter; width: 15; height: 15; farbe: leiste.l.text; zeichen: "mehr" }
                    Schrift { anchors.horizontalCenter: parent.horizontalCenter; text: reihe.count - leiste.passen; color: leiste.l.text; font.pixelSize: 12 }
                }
                MouseArea { id: mehrmaus; anchors.fill: parent; hoverEnabled: true; onClicked: mehr.zeigeAlle() }
                Hinweis { wo: mehr; zeigen: mehrmaus.containsMouse; text: "Weitere offene Programme" }
            }

            Item {
                id: mitte
                readonly property bool dehnt: true
                visible: leiste.hat("tipp")
                Layout.column: leiste.spalte(leiste.platz("tipp"))
                Layout.row: leiste.zeile(leiste.platz("tipp"))
                // Eine Leiste, die so lang ist wie ihr Inhalt, hält nur Platz für den kleinen Tippknopf frei.
                readonly property int mindestens: leiste.rechnet && leiste.tipps.length > 0 ? 40 : 0
                Layout.fillWidth: true
                Layout.fillHeight: true
                readonly property bool passt: !leiste.hochkant && tipp.implicitWidth + (funki.visible ? 2 * funki.width + 12 : 0) <= width
                Image {
                    id: funki
                    visible: leiste.w.figur === true && !leiste.zweit && !leiste.rechnet && (leiste.hochkant || mitte.width > width)
                    width: Math.min(52, leiste.dicke - 14)
                    height: width
                    source: "../daten/funki.svg"
                    sourceSize: Qt.size(104, 104)
                    fillMode: Image.PreserveAspectFit
                    x: tipp.visible ? tipp.x - width - 6 : (parent.width - width) / 2
                    readonly property real ruhe: leiste.hochkant ? parent.height - height - 48 : (parent.height - height) / 2
                    y: ruhe
                    Accessible.role: Accessible.Button
                    Accessible.name: "Funki: Trick-Sammlung zeigen"
                    Accessible.onPressAction: K.zeige("tricks")
                    MouseArea {
                        id: funkimaus
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: K.zeige("tricks")
                    }
                    Hinweis { wo: funki; zeigen: funkimaus.containsMouse; text: "Funki zeigt dir deine Tricks" }
                    // Ein kleiner Hüpfer, wenn ein neuer Tipp kommt
                    SequentialAnimation {
                        id: huepfer
                        NumberAnimation { target: funki; property: "y"; to: funki.ruhe - 8; duration: leiste.dauer; easing.type: Easing.OutQuad }
                        NumberAnimation { target: funki; property: "y"; to: funki.ruhe; duration: leiste.dauer; easing.type: Easing.InQuad }
                        onStopped: funki.y = Qt.binding(() => funki.ruhe)
                    }
                    Connections {
                        target: tipp
                        function onJetztChanged() { huepfer.restart(); }
                    }
                }
                Tipp {
                    id: tipp
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: leiste.fest === "u" ? parent.height - height : leiste.fest === "o" ? 0 : (parent.height - height) / 2
                    skin: leiste.skin
                    fest: leiste.fest
                    passend: leiste.tipps
                    visible: opacity > 0 && passend.length > 0 && mitte.passt && !leiste.zweit
                    opacity: leiste.still ? 0 : 1
                    Behavior on opacity { NumberAnimation { duration: leiste.dauer; easing.type: Easing.InOutQuad } }
                    guss: leiste.guss
                    hoehe: leiste.guss ? leiste.dicke : Math.min(leiste.dicke - (leiste.fest ? 6 : 10), 54)
                }
                // Kein Platz für den ganzen Satz (senkrechte oder volle Leiste): ein Knopf, der die Sammlung öffnet.
                Rectangle {
                    id: knopf
                    visible: leiste.tipps.length > 0 && !leiste.zweit && !mitte.passt && (leiste.hochkant ? mitte.height : mitte.width) >= 34
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: leiste.hochkant ? parent.height - height - 6 : (parent.height - height) / 2
                    width: 32; height: 32
                    radius: leiste.skin.symbole.radius > 0 ? 16 : 0
                    color: leiste.skin.tipp.flaeche
                    border.width: leiste.skin.tipp.rand ? 1 : 0
                    border.color: leiste.skin.tipp.rand || "transparent"
                    Accessible.role: Accessible.Button
                    Accessible.name: "Tipp zeigen"
                    Accessible.onPressAction: K.zeige("tricks")
                    Bild { anchors.centerIn: parent; width: 18; height: 18; zeichen: "tipp"; farbe: leiste.skin.tipp.text }
                    MouseArea {
                        id: knopfmaus
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: K.zeige("tricks")
                    }
                    Hinweis {
                        wo: knopf
                        zeigen: knopfmaus.containsMouse
                        text: tipp.jetzt ? "Tipp: " + tipp.jetzt.tasten.join(" + ") + " " + tipp.jetzt.text : ""
                    }
                }
            }

            Repeater {
                model: leiste.hat("ablage") ? K.ablage : 0
                delegate: AblageFeld {
                    skin: leiste.skin
                    hochkant: leiste.hochkant
                    dicke: leiste.dicke
                    eng: leiste.eng
                    fest: leiste.fest
                    guss: leiste.guss
                    visible: index < leiste.a.anzahl && leiste.hat("ablage")
                    Layout.column: leiste.spalte(leiste.platz("ablage") + index)
                    Layout.row: leiste.zeile(leiste.platz("ablage") + index)
                    onEinsetzen: K.fuegeEin(model.id)
                }
            }

            // ------------------------------------------------ Läuft eine Aufnahme, steht hier die Zeit; ein Klick beendet sie.
            Item {
                id: film
                readonly property bool schreibt: Film.stand.lage === "schreibt"
                visible: leiste.meldet && (Film.stand.lage === "laeuft" || schreibt)
                Layout.column: leiste.spalte(leiste.meldeplatz)
                Layout.row: leiste.zeile(leiste.meldeplatz)
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : filmzeile.implicitWidth + 24
                Layout.preferredHeight: leiste.hochkant ? filmzeile.implicitHeight + 16 : leiste.dicke
                Accessible.role: Accessible.Button
                Accessible.name: "Aufnahme beenden"
                Accessible.onPressAction: Film.stopp()
                Lasche {
                    anchors.fill: parent
                    fest: leiste.fest
                    ecke: leiste.ecke
                    anchors.margins: leiste.fest ? 0 : 5
                    farbe: filmmaus.containsMouse ? "#e0483d" : "#c4342b"
                }
                Grid {
                    id: filmzeile
                    anchors.centerIn: parent
                    columns: leiste.hochkant ? 1 : 2
                    spacing: 7
                    horizontalItemAlignment: Grid.AlignHCenter
                    verticalItemAlignment: Grid.AlignVCenter
                    Rectangle { width: 12; height: 12; radius: filmmaus.containsMouse ? 2 : 6; color: "#ffffff"; opacity: film.schreibt ? .5 : 1 }
                    Schrift { text: Film.stand.zeit; color: "#ffffff"; font.pixelSize: leiste.hochkant ? 12 : 14; font.weight: Font.DemiBold }
                }
                MouseArea { id: filmmaus; anchors.fill: parent; hoverEnabled: true; onClicked: Film.stopp() }
                Hinweis { wo: film; zeigen: filmmaus.containsMouse; text: film.schreibt ? "Das Video wird gespeichert …" : "Aufnahme beenden" }
            }

            // ------------------------------------------------ KI: sichtbar, solange sie an ist
            Item {
                id: kiknopf
                readonly property var s: Ki.stand
                visible: leiste.meldet && s.knopf
                Layout.column: leiste.spalte(leiste.meldeplatz + 1)
                Layout.row: leiste.zeile(leiste.meldeplatz + 1)
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : 36
                Layout.preferredHeight: leiste.hochkant ? 34 : leiste.dicke
                Accessible.role: Accessible.Button
                Accessible.name: "KI: " + s.stufenname
                Accessible.onPressAction: K.zeige("ki")
                Lasche {
                    anchors.fill: parent
                    fest: leiste.fest
                    ecke: leiste.ecke
                    anchors.margins: leiste.fest ? 0 : 5
                    farbe: Qt.alpha(leiste.l.text, kimaus.containsMouse || K.modus === "ki" ? .13 : 0)
                }
                Bild { anchors.centerIn: parent; width: 20; height: 20; zeichen: "ki"; farbe: kiknopf.s.laeuft.length ? leiste.l.akzent : leiste.l.text; opacity: kiknopf.s.an ? 1 : .45 }
                MouseArea {
                    id: kimaus
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    onClicked: e => {
                        if (e.button === Qt.LeftButton) { K.zeige("ki"); return; }
                        const p = mapToGlobal(e.x, e.y);
                        K.menueGezeigt({ zeilen: (kiknopf.s.an ? [
                            { name: "Zu markiertem Text fragen …", bild: "ki", tun: "ki-frage" },
                            { name: kiknopf.s.helfer + " starten", bild: "terminal", tun: "ki-start" },
                            { name: "KI ausschalten", bild: "aus", tun: "ki-aus" },
                            { trenner: true }] : []).concat([{ name: "Was darf die KI?", bild: "regler", tun: "ki" }]) }, p.x, p.y);
                    }
                }
                Hinweis { wo: kiknopf; zeigen: kimaus.containsMouse; text: "KI: " + kiknopf.s.stufenname + (kiknopf.s.laeuft.length ? ", läuft gerade" : "") }
            }

            // ------------------------------------------------ Spielmodus: sichtbar, solange er an ist; ein Klick beendet ihn.
            Leistenknopf {
                visible: leiste.meldet && Spiel.stand.an
                leiste: raster.leiste
                breite: 36
                zeichen: "spielgeraet"
                name: "Spielmodus ausschalten"
                onGeklickt: Spiel.setze(false)
                Layout.column: leiste.spalte(leiste.meldeplatz + 2)
                Layout.row: leiste.zeile(leiste.meldeplatz + 2)
            }

            // ------------------------------------------------ Bildschirmzeit eines Kindes: die letzte halbe Stunde zählt hier herunter
            Item {
                id: kindzeit
                readonly property var s: Kinder.eigen
                readonly property bool da: s.name !== undefined && s.rest !== null
                readonly property bool knapp: da && s.rest <= 300
                visible: leiste.meldet && da && s.rest <= 1800
                Layout.column: leiste.spalte(leiste.meldeplatz + 3)
                Layout.row: leiste.zeile(leiste.meldeplatz + 3)
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : kindzeile.implicitWidth + 20
                Layout.preferredHeight: leiste.hochkant ? kindzeile.implicitHeight + 14 : leiste.dicke
                Accessible.role: Accessible.Button
                Accessible.name: hinweis.text
                Accessible.onPressAction: K.oeffne_einstellungen("kinder")
                Lasche {
                    anchors.fill: parent
                    fest: leiste.fest
                    ecke: leiste.ecke
                    anchors.margins: leiste.fest ? 0 : 5
                    farbe: kindzeit.knapp ? (kindmaus.containsMouse ? "#d9661f" : "#b84f0c") : Qt.alpha(leiste.l.text, kindmaus.containsMouse ? .13 : 0)
                }
                Grid {
                    id: kindzeile
                    readonly property color farbe: kindzeit.knapp ? "#ffffff" : leiste.l.text
                    anchors.centerIn: parent
                    columns: leiste.hochkant ? 1 : 2
                    spacing: 6
                    horizontalItemAlignment: Grid.AlignHCenter
                    verticalItemAlignment: Grid.AlignVCenter
                    Bild { width: 18; height: 18; zeichen: "uhr"; farbe: kindzeile.farbe }
                    Schrift { text: (kindzeit.da ? Math.max(0, Math.ceil(kindzeit.s.rest / 60)) : 0) + " Min."; color: kindzeile.farbe; font.pixelSize: leiste.hochkant ? 11 : 13; font.weight: Font.DemiBold }
                }
                MouseArea { id: kindmaus; anchors.fill: parent; hoverEnabled: true; onClicked: K.oeffne_einstellungen("kinder") }
                Hinweis { id: hinweis; wo: kindzeit; zeigen: kindmaus.containsMouse; text: !kindzeit.da ? "" : kindzeit.s.rest > 0 ? "Noch " + kindzeit.s.text + (kindzeit.s.grund === "schlaf" ? " bis zur Schlafenszeit" : " für heute") : "Die Zeit ist um" }
            }

            // ------------------------------------------------ Infobereich
            Leistenknopf {
                id: falte
                property bool auf: false
                visible: leiste.w.infofalte && leiste.hat("info") && K.info.count > 0
                leiste: raster.leiste
                breite: 26
                zeichen: leiste.hochkant ? (auf ? "runter" : "hoch") : auf ? "vor" : "zurueck"
                name: auf ? "Kleine Symbole einklappen" : "Kleine Symbole zeigen"
                onGeklickt: auf = !auf
                Layout.column: leiste.spalte(leiste.platz("info"))
                Layout.row: leiste.zeile(leiste.platz("info"))
            }
            Repeater {
                model: leiste.hat("info") ? K.info : 0
                delegate: Item {
                    id: eintrag
                    required property var model
                    required property int index
                    visible: leiste.hat("info") && (!falte.visible || falte.auf)
                    Layout.column: leiste.spalte(leiste.platz("info") + 1 + index)
                    Layout.row: leiste.zeile(leiste.platz("info") + 1 + index)
                    Layout.preferredWidth: leiste.hochkant ? leiste.dicke : 30 + (zusatz.text ? zusatz.implicitWidth + 4 : 0)
                    Layout.preferredHeight: leiste.hochkant ? 30 : leiste.dicke
                    Accessible.role: Accessible.Button
                    Accessible.name: model.name
                    Lasche {
                        anchors.fill: parent
                        fest: leiste.fest
                        ecke: leiste.ecke
                        anchors.margins: leiste.fest ? 0 : 5
                        farbe: Qt.alpha(leiste.l.text, infomaus.containsMouse ? .13 : 0)
                    }
                    Row {
                        anchors.centerIn: parent
                        spacing: 4
                        Bild { width: 20; height: 20; symbol: eintrag.model.bild }
                        Schrift { id: zusatz; visible: text !== "" && !leiste.hochkant; text: eintrag.model.text; color: leiste.l.text; font.pixelSize: 12 }
                    }
                    MouseArea {
                        id: infomaus
                        anchors.fill: parent
                        hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
                        onClicked: e => {
                            K.klappe_zu();
                            const p = eintrag.mapToGlobal(0, 0);
                            K.infoKlick(eintrag.model.id, e.button === Qt.LeftButton ? 1 : e.button === Qt.RightButton ? 3 : 2, p.x, p.y);
                        }
                    }
                    Hinweis { wo: eintrag; zeigen: infomaus.containsMouse; text: eintrag.model.name }
                }
            }

            // ------------------------------------------------ Akkus von Maus, Tastatur, Kopfhörern: das leerste Gerät, auffällig erst, wenn es fast leer ist
            Item {
                id: zubehoer
                readonly property var liste: Zubehoer.liste
                readonly property var g: liste.length ? liste[0] : null
                readonly property bool niedrig: g !== null && g.niedrig
                readonly property bool dringend: g !== null && g.kritisch
                readonly property color farbe: dringend ? "#ffffff" : leiste.l.text
                readonly property int ort: leiste.platz(leiste.zubehoerort) + (leiste.zubehoerort === "info" ? 190 : 0)
                visible: leiste.zubehoerort !== "" && g !== null && (leiste.w.zubehoer === "immer" || leiste.w.zubehoer === "niedrig" && niedrig)
                Layout.column: leiste.spalte(ort)
                Layout.row: leiste.zeile(ort)
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : zubehoerzeile.implicitWidth + 16
                Layout.preferredHeight: leiste.hochkant ? zubehoerzeile.implicitHeight + 14 : leiste.dicke
                Accessible.role: Accessible.Button
                Accessible.name: zubehoerhinweis.text
                Accessible.onPressAction: menue()
                function menue() {
                    const p = mapToGlobal(0, 0);
                    K.menueGezeigt({ zeilen: liste.map(z => ({ name: z.name + ": " + z.text + (z.laedt && z.bekannt ? ", lädt" : ""), bild: z.zeichen, tun: () => K.oeffne_einstellungen("strom") })).concat([
                        { trenner: true },
                        { name: "Nur zeigen, wenn einer fast leer ist", haken: leiste.w.zubehoer === "niedrig", tun: () => K.anpassen("zubehoer", leiste.w.zubehoer === "niedrig" ? "immer" : "niedrig") }],
                        Widgets.gibtEs("zubehoer") ? [] : [{ name: "Als Widget auf den Schreibtisch", bild: "plus", tun: () => Zubehoer.alsWidget() }],
                        [{ name: "Akku und Energie …", bild: "zahnrad", tun: () => K.oeffne_einstellungen("strom") }]) }, p.x, p.y);
                }
                Lasche {
                    anchors.fill: parent
                    fest: leiste.fest
                    ecke: leiste.ecke
                    anchors.margins: leiste.fest ? 0 : 5
                    farbe: zubehoer.dringend ? (zubehoermaus.containsMouse ? "#d9661f" : "#b84f0c") : Qt.alpha(leiste.l.text, zubehoermaus.containsMouse ? .13 : 0)
                }
                Grid {
                    id: zubehoerzeile
                    anchors.centerIn: parent
                    columns: leiste.hochkant ? 1 : 2
                    spacing: leiste.hochkant ? 2 : 5
                    horizontalItemAlignment: Grid.AlignHCenter
                    verticalItemAlignment: Grid.AlignVCenter
                    Item {
                        readonly property int mass: leiste.dicke < 34 ? 14 : 18       // in schmalen Leisten kleiner, sonst stößt der Balken an den Rand
                        width: 20; height: mass + 6
                        Bild { width: parent.mass; height: width; x: (20 - width) / 2; zeichen: zubehoer.g ? zubehoer.g.zeichen : ""; farbe: zubehoer.farbe }
                        Rectangle {
                            visible: zubehoer.g !== null && zubehoer.g.bekannt       // sonst sähe es nach leer aus
                            y: parent.mass + 2.5; width: 20; height: 3; radius: 1.5
                            color: zubehoer.niedrig && !zubehoer.dringend ? Qt.alpha("#ff6a3d", .45) : Qt.alpha(zubehoer.farbe, .3)
                            Rectangle {
                                width: zubehoer.g ? Math.max(3, 20 * zubehoer.g.prozent / 100) : 0; height: 3; radius: 1.5
                                color: zubehoer.niedrig && !zubehoer.dringend ? "#ff6a3d" : zubehoer.farbe
                            }
                        }
                    }
                    Schrift { visible: zubehoer.niedrig; text: zubehoer.g ? zubehoer.g.text : ""; color: zubehoer.farbe; font.pixelSize: leiste.hochkant ? 11 : 13; font.weight: Font.DemiBold }
                }
                MouseArea {
                    id: zubehoermaus
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    onClicked: zubehoer.menue()
                }
                Hinweis { id: zubehoerhinweis; wo: zubehoer; zeigen: zubehoermaus.containsMouse && K.modus === ""; text: zubehoer.liste.map(z => z.name + ": " + z.text + (z.laedt && z.bekannt ? ", lädt" : "")).join("\n") }
            }

            // ------------------------------------------------ Netz, Ton, Akku
            Item {
                id: lagebild
                readonly property var s: K.system
                readonly property bool akku: s.akku >= 0 && leiste.w.akkuzeigen
                visible: leiste.hat("lage")
                Layout.column: leiste.spalte(leiste.platz("lage") + 1)
                Layout.row: leiste.zeile(leiste.platz("lage") + 1)
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : Math.round(lagereihe.implicitWidth * lagereihe.scale) + 24
                Layout.preferredHeight: leiste.hochkant ? lagereihe.implicitHeight + 16 : leiste.dicke
                Accessible.role: Accessible.Button
                Accessible.name: "Netz, Ton und Akku"
                Accessible.onPressAction: K.zeige("schnell")
                Lasche {
                    anchors.fill: parent
                    fest: leiste.fest
                    ecke: leiste.ecke
                    anchors.margins: leiste.fest ? 0 : 5
                    farbe: Qt.alpha(leiste.l.text, lagemaus.containsMouse || K.modus === "schnell" ? .13 : 0)
                }
                Fuge { visible: leiste.guss && staerke > 0; liegend: leiste.hochkant; farbe: leiste.l.text; staerke: leiste.fuge }
                Grid {
                    id: lagereihe
                    anchors.centerIn: parent
                    scale: leiste.hochkant ? 1 : Math.max(1, Math.min(Thema.mass, (leiste.dicke - 6) / 21))
                    flow: leiste.hochkant ? Grid.TopToBottom : Grid.LeftToRight
                    columns: leiste.hochkant ? 1 : 6
                    spacing: 9
                    Bild { visible: !lagebild.akku && !leiste.w.netzzeigen && !leiste.w.tonzeigen; width: 19; height: 19; farbe: leiste.l.text; zeichen: "regler" }
                    Bild { visible: leiste.w.netzzeigen; width: 19; height: 19; farbe: leiste.l.text; zeichen: ({ wlan: "wlan", kabel: "kabel" })[lagebild.s.netzart] || "keinnetz" }
                    Bild { visible: leiste.w.tonzeigen; width: 19; height: 19; farbe: leiste.l.text; zeichen: lagebild.s.stumm || lagebild.s.ton <= 0 ? "stumm" : lagebild.s.ton < 50 ? "leise" : "ton" }
                    Item {
                        visible: lagebild.akku
                        width: 21; height: 19
                        Bild { width: 21; height: 21; y: -1; farbe: leiste.l.text; zeichen: "akku" }
                        Rectangle {
                            x: 3.5; y: 7.5; height: 4.5; radius: 1
                            width: Math.max(1, 11.5 * lagebild.s.akku / 100)
                            color: lagebild.s.akku <= 15 && !lagebild.s.laedt ? "#ff6a3d" : leiste.l.text
                        }
                        Bild { visible: lagebild.s.laedt; width: 13; height: 13; x: 4; y: -5; farbe: leiste.l.akzent; zeichen: "blitz"; strich: 2.6 }
                    }
                    Schrift { visible: leiste.w.akkuprozent && lagebild.akku; text: lagebild.s.akku + " %"; color: leiste.l.text; font.pixelSize: leiste.hochkant ? 11 : 13 }
                }
                MouseArea {
                    id: lagemaus
                    anchors.fill: parent
                    anchors.leftMargin: leiste.hochkant ? -leiste.spalt.links : 0
                    anchors.rightMargin: leiste.hochkant ? -leiste.spalt.rechts : 0
                    anchors.topMargin: leiste.hochkant ? 0 : -leiste.spalt.oben
                    anchors.bottomMargin: leiste.hochkant ? 0 : -leiste.spalt.unten
                    hoverEnabled: true
                    onClicked: K.zeige("schnell")
                    Rad { id: lagerad }
                    onWheel: e => {
                        if (leiste.w.radlage === "nichts") { e.accepted = false; return; }
                        const n = lagerad.rasten(e);
                        if (n) K.rad(leiste.w.radlage, n);
                    }
                }
                Hinweis {
                    wo: lagebild
                    zeigen: lagemaus.containsMouse && K.modus === ""
                    text: (lagebild.s.netz ? "Verbunden mit " + lagebild.s.netz : "Kein Netz") + (lagebild.s.ton >= 0 ? "\nTon " + (lagebild.s.stumm ? "aus" : lagebild.s.ton + " %") : "")
                        + (lagebild.s.akku >= 0 ? "\nAkku " + lagebild.s.akku + " %" + (lagebild.s.akkutext ? ", " + lagebild.s.akkutext : "") : "")
                }
            }

            // ------------------------------------------------ Widgets am Rand: weg und wieder da. Nur wenn dort welche sind.
            Leistenknopf {
                readonly property int ort: leiste.platz(leiste.randort) + ({ uhr: 1, lage: 2, info: 191 }[leiste.randort] || 0)
                visible: leiste.w.randknopf && leiste.randort !== "" && Widgets.amRand
                leiste: raster.leiste
                breite: 34
                zeichen: "randleiste"
                name: Widgets.randZu ? "Widgets am Rand zeigen" : "Widgets am Rand verstecken"
                gedrueckt: !Widgets.randZu
                tun: "randwidgets"
                Layout.column: leiste.spalte(ort)
                Layout.row: leiste.zeile(ort)
            }

            // ------------------------------------------------ Uhr
            Item {
                id: uhr
                property date jetzt: new Date()
                visible: leiste.hat("uhr")
                Layout.column: leiste.spalte(leiste.platz("uhr") + 2)
                Layout.row: leiste.zeile(leiste.platz("uhr") + 2)
                readonly property bool eine: !leiste.hochkant && (leiste.w.uhrzeilen === "eine" || leiste.zweit && leiste.dicke < 38)
                function woche(d) {     // nach ISO 8601: Die Woche gehört zu dem Jahr, in dem ihr Donnerstag liegt.
                    const t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
                    t.setUTCDate(t.getUTCDate() + 4 - (t.getUTCDay() || 7));
                    return Math.ceil(((t - Date.UTC(t.getUTCFullYear(), 0, 1)) / 864e5 + 1) / 7);
                }
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : zeit.implicitWidth + 26
                Layout.preferredHeight: leiste.hochkant ? zeit.implicitHeight + 14 : leiste.dicke
                Accessible.role: Accessible.Button
                Accessible.name: "Uhr, Kalender und Meldungen"
                Accessible.onPressAction: K.zeige("zeit")
                Timer {
                    interval: 1000
                    running: true
                    repeat: true
                    onTriggered: {
                        const n = new Date();
                        if (leiste.w.sekunden || n.getMinutes() !== uhr.jetzt.getMinutes() || n.getDate() !== uhr.jetzt.getDate()) {
                            uhr.jetzt = n;
                        }
                    }
                }
                Lasche {
                    anchors.fill: parent
                    fest: leiste.fest
                    ecke: leiste.ecke
                    anchors.margins: leiste.fest ? 0 : 5
                    farbe: Qt.alpha(leiste.l.text, uhrmaus.containsMouse || K.modus === "zeit" ? .13 : 0)
                }
                Fuge { visible: leiste.guss && staerke > 0; liegend: leiste.hochkant; farbe: leiste.l.text; staerke: leiste.fuge }
                Grid {
                    id: zeit
                    flow: uhr.eine ? Grid.LeftToRight : Grid.TopToBottom
                    columns: uhr.eine ? 2 : 1
                    layoutDirection: Qt.RightToLeft     // nebeneinander steht das Datum vorn
                    columnSpacing: 9
                    horizontalItemAlignment: Grid.AlignHCenter
                    verticalItemAlignment: Grid.AlignVCenter
                    anchors.centerIn: parent
                    Schrift {
                        text: Qt.formatTime(uhr.jetzt, (leiste.w.uhrformat === "12" ? "h:mm" : "HH:mm") + (leiste.w.sekunden ? ":ss" : "") + (leiste.w.uhrformat === "12" ? " AP" : ""))
                        color: leiste.l.text
                        font.pixelSize: Math.round((leiste.dicke < 44 ? 13 : leiste.guss ? 16 : 15) * leiste.w.uhrgroesse / 100 * leiste.wuchs)
                    }
                    Schrift {
                        visible: (leiste.dicke >= 38 || uhr.eine) && leiste.w.uhrdatum !== "aus"
                        text: (leiste.w.uhrwoche ? "KW " + uhr.woche(uhr.jetzt) + (leiste.hochkant ? "\n" : "  ") : "")
                            + (leiste.w.uhrdatum === "wochentag" ? uhr.jetzt.toLocaleDateString(Qt.locale("de_DE"), "ddd, d. MMM") : leiste.w.uhrdatum === "lang" ? uhr.jetzt.toLocaleDateString(Qt.locale("de_DE"), leiste.hochkant ? "ddd\nd. MMM" : "dddd, d. MMMM") : Qt.formatDate(uhr.jetzt, leiste.hochkant && leiste.dicke < 76 ? "dd.MM." : "dd.MM.yyyy"))
                        horizontalAlignment: Text.AlignHCenter
                        color: leiste.l.text
                        font.pixelSize: Math.round((uhr.eine ? (leiste.dicke < 44 ? 13 : 15) : leiste.dicke < 44 ? 11 : 12) * leiste.w.uhrgroesse / 100 * leiste.wuchs)
                    }
                }
                Rectangle {
                    visible: K.meldungen.length > 0
                    x: parent.width - 9
                    y: parent.height / 2 - 18
                    width: 8; height: 8; radius: 4
                    color: leiste.l.akzent
                }
                MouseArea {
                    id: uhrmaus
                    anchors.fill: parent
                    anchors.leftMargin: leiste.hochkant ? -leiste.spalt.links : 0
                    anchors.rightMargin: leiste.hochkant ? -leiste.spalt.rechts : 0
                    anchors.topMargin: leiste.hochkant ? 0 : -leiste.spalt.oben
                    anchors.bottomMargin: leiste.hochkant ? 0 : -leiste.spalt.unten
                    hoverEnabled: true
                    onClicked: K.zeige("zeit")
                }
                Hinweis { wo: uhr; zeigen: uhrmaus.containsMouse && K.modus === ""; text: uhr.jetzt.toLocaleDateString(Qt.locale("de_DE"), "dddd, d. MMMM yyyy") }
            }
        }
    }
}
