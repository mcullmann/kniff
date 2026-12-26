import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import "Tipps.js" as Tipps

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
    readonly property int dauer: Math.round(1.6 * w.tempo)
    readonly property var tipps: K.tippsAn ? Tipps.passende(K.gelernt, K.fensterzahl, Werk.tasten) : []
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

    // ---- Leiste versteckt sich (Bastler): Sie fährt aus dem Bild und lässt nur einen schmalen Streifen für die Maus übrig.
    property bool drauf: false
    readonly property bool gebraucht: !w.verstecken || zweit || drauf || K.modus !== "" || K.winGehalten || (vorschau !== null && vorschau.visible)
    property bool zu: false
    onGebrauchtChanged: if (gebraucht) { gleich.stop(); zu = false; } else gleich.restart()
    onZuChanged: K.leisteZu(nr, zu)
    Timer { id: gleich; interval: 650; onTriggered: leiste.zu = true }
    property real raus: zu ? (hochkant ? width : height) : 0
    Behavior on raus { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    transform: Translate {
        x: leiste.lage.seite === "links" ? -leiste.raus : leiste.lage.seite === "rechts" ? leiste.raus : 0
        y: leiste.lage.seite === "unten" ? leiste.raus : leiste.lage.seite === "oben" ? -leiste.raus : 0
    }

    // ---- Viele offene Programme: Was nicht mehr passt, wandert hinter den Knopf „Mehr“. Start, Infobereich und Uhr bleiben immer stehen.
    property int passen: 999
    function messe() {
        const lang = hochkant ? raster.height : raster.width, luft = hochkant ? raster.rowSpacing : raster.columnSpacing;
        let rest = lang, knoepfe = [];
        for (let i = 0; i < raster.children.length; i++) {     // mit "of" kann Qt 6.4 diese Liste nicht durchgehen
            const k = raster.children[i];
            if (k.istProgramm) knoepfe.push(k);
            else if (k.visible && k !== mehr && k !== mitte && k.implicitWidth !== undefined) {
                const p = hochkant ? k.Layout.preferredHeight : k.Layout.preferredWidth, eigen = hochkant ? k.implicitHeight : k.implicitWidth;
                rest -= (p >= 0 ? p : eigen) + luft;
            }
        }
        const gross = knoepfe.map(k => (hochkant ? k.Layout.preferredHeight : k.Layout.preferredWidth) + luft);
        const alle = gross.reduce((a, b) => a + b, 0);
        if (rechnet && geordnet) {
            const drumherum = hochkant ? raster.anchors.topMargin + raster.anchors.bottomMargin : raster.anchors.leftMargin + raster.anchors.rightMargin;
            K.leisteLang(nr, Math.ceil(lang - rest + alle + drumherum + mitte.mindestens));
        }
        if (alle <= rest) { passen = 999; return; }
        let n = 0, summe = mehr.laenge + luft;
        while (n < gross.length && summe + gross[n] <= rest) summe += gross[n++];
        passen = n;
        suche_ziel();
    }
    // Mit gedrückter Maus ein Programm an einen anderen Platz ziehen
    function ziehe(s, x, y) {
        const p = s.mapToItem(raster, x, y);
        for (let i = 0; i < reihe.count; i++) {
            const n = reihe.itemAt(i);
            if (!n || n === s || !n.visible) continue;
            const m = hochkant ? n.y + n.height / 2 : n.x + n.width / 2, wo = hochkant ? p.y : p.x;
            const drueber = hochkant ? p.y > n.y && p.y < n.y + n.height : p.x > n.x && p.x < n.x + n.width;
            if (drueber && (i > s.index ? wo > m : wo < m)) { K.setzeAn(s.model.id, i); return; }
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
        source: leiste.lage.bild > 0 ? "image://kniff/leiste/" + leiste.nr + "/" + leiste.lage.bild : ""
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
            Behavior on opacity { NumberAnimation { duration: leiste.dauer } }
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
            acceptedButtons: Qt.LeftButton | Qt.RightButton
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
            onWheel: e => {
                const vor = e.angleDelta.y > 0;
                if (leiste.w.mausrad === "ton") K.setzeTon(K.system.ton + (vor ? 4 : -4));
                else if (leiste.w.mausrad === "flaeche") K.tue(vor ? "flaeche-zurueck" : "flaeche-vor");
            }
            onClicked: e => {
                if (zieht) { zieht = false; return; }
                K.klappe_zu();
                if (e.button === Qt.RightButton) {
                    const p = mapToGlobal(e.x, e.y);
                    K.menueGezeigt({ zeilen: [
                        { name: "Skin wählen …", bild: "pinsel", tun: "skins" },
                        { name: "Platz der Leiste", bild: "fenster", unter: Object.entries({ unten: "Unten", oben: "Oben", links: "Links", rechts: "Rechts" }).map(([k, name]) => (
                            { name: name, haken: leiste.lage.seite === k, tun: () => K.anpassen(leiste.zweit ? "zweitleiste" : "seite", k) })).concat([
                            { trenner: true },
                            { name: "Mit der Maus verschieben", haken: leiste.w.leisteziehen, tun: () => K.anpassen("leisteziehen", !leiste.w.leisteziehen) }]) },
                        { name: "Tastaturkarte", bild: "tastatur", tun: "karte" },
                        { name: "Trick-Sammlung", bild: "stern", tun: "tricks" },
                        { trenner: true },
                        { name: "Lerntipps zeigen", bild: "tipp", haken: K.tippsAn, tun: () => K.tippsAn = !K.tippsAn },
                        { name: "Alle Lerntipps noch einmal", bild: "neustart", tun: () => { K.gelernt = []; K.tippsAn = true; } }
                    ] }, p.x, p.y);
                }
            }
        }

        // ------------------------------------------------ Startknopf: Er füllt die Ecke des Bildschirms ganz aus.
        Item {
            id: start
            visible: !leiste.zweit
            // An einem freien Ende der Leiste folgt der Knopf ihrer Rundung.
            readonly property string ende: leiste.hochkant ? "u" : "l"
            readonly property bool rund: leiste.lage.teilweise && !leiste.lage.rand.includes(ende)
            readonly property var feld: leiste.skin.startfeld
            readonly property bool wach: startmaus.containsMouse || K.modus === "start"
            width: !visible ? 0 : leiste.hochkant ? leiste.dicke : Math.round(Math.max(leiste.dicke * 1.12, 52) * leiste.w.startbreite / 100)
            height: !visible ? 0 : leiste.hochkant ? Math.round(72 * leiste.w.startbreite / 100) : leiste.dicke
            y: leiste.hochkant ? parent.height - height : 0
            Accessible.role: Accessible.Button
            Accessible.name: "Start"
            Accessible.onPressAction: K.zeige("start")
            Lasche {
                anchors.fill: parent
                anchors.margins: leiste.fest === "" ? 6 : 0
                fest: leiste.fest === "" ? "" : start.rund ? leiste.fest + (leiste.hochkant ? "o" : "r") : (leiste.lage.seite === "rechts" ? "r" : "l") + (leiste.lage.seite === "oben" ? "o" : "u")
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
            Bild {
                anchors.centerIn: parent
                width: Math.min(Math.round(leiste.dicke * .5), 34)
                height: width
                scale: startmaus.pressed ? .92 : start.wach ? 1.08 : 1
                Behavior on scale { NumberAnimation { duration: leiste.dauer; easing.type: Easing.OutCubic } }
                source: "image://kniff/start/" + hex(leiste.skin.startknopf[0]) + "/" + hex(leiste.skin.startknopf[1]) + "/" + leiste.w.startzeichen
            }
            MouseArea {
                id: startmaus
                anchors.fill: parent
                anchors.leftMargin: leiste.lage.seite === "rechts" ? 0 : -leiste.spalt.links
                anchors.rightMargin: leiste.lage.seite === "rechts" ? -leiste.spalt.rechts : 0
                anchors.topMargin: leiste.lage.seite === "oben" ? -leiste.spalt.oben : 0
                anchors.bottomMargin: leiste.lage.seite === "oben" ? 0 : -leiste.spalt.unten
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                onClicked: e => e.button === Qt.RightButton ? K.tue("schnellmenue") : K.zeige("start")
            }
            Hinweis { wo: start; zeigen: startmaus.containsMouse && K.modus === ""; text: "Start" }
        }

        // Ganz am anderen Ende, wie in Windows: ein schmaler Streifen, der den Schreibtisch zeigt.
        Item {
            id: zeigt
            visible: !leiste.hochkant && leiste.w.schreibtischstreifen && leiste.lage.rand.includes("r") && leiste.geteilt === leiste.zweit
            width: visible ? 9 : 0
            height: parent.height
            x: parent.width - width
            Accessible.role: Accessible.Button
            Accessible.name: "Schreibtisch zeigen"
            Accessible.onPressAction: K.tue("schreibtisch")
            Fuge { visible: !leiste.frei; farbe: leiste.l.text; staerke: Math.max(leiste.fuge, .2) }
            Rectangle { visible: !leiste.frei; anchors.fill: parent; color: Qt.alpha(leiste.l.text, zeigtmaus.containsMouse ? .22 : 0) }
            MouseArea {
                id: zeigtmaus
                anchors.fill: parent
                anchors.rightMargin: -leiste.spalt.rechts
                anchors.topMargin: -leiste.spalt.oben
                anchors.bottomMargin: -leiste.spalt.unten
                hoverEnabled: true
                onClicked: { K.klappe_zu(); K.tue("schreibtisch"); }
            }
            Hinweis { wo: zeigt; zeigen: zeigtmaus.containsMouse; text: "Schreibtisch zeigen" }
        }

        // Das Licht unter dem aktiven Programm: Es gleitet zum nächsten, statt zu springen.
        Item {
            id: gleiter
            readonly property Item ziel: leiste.ziel
            readonly property var y_: leiste.skin.symbole
            readonly property bool glanz: y_.form === "glanz"
            property color ton: ziel ? ziel.ton : leiste.l.akzent
            Behavior on ton { ColorAnimation { duration: leiste.dauer } }
            visible: leiste.guss && opacity > 0
            opacity: ziel ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: leiste.dauer } }
            property bool da: false
            x: ziel ? raster.x + ziel.x : 0
            y: ziel ? raster.y + ziel.y : 0
            width: ziel ? ziel.width : 0
            height: ziel ? ziel.height : 0
            onZielChanged: Qt.callLater(() => da = ziel !== null)
            Behavior on x { enabled: gleiter.da; NumberAnimation { duration: leiste.dauer * 1.4; easing.type: Easing.OutCubic } }
            Behavior on y { enabled: gleiter.da; NumberAnimation { duration: leiste.dauer * 1.4; easing.type: Easing.OutCubic } }
            Behavior on width { enabled: gleiter.da; NumberAnimation { duration: leiste.dauer } }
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
                visible: leiste.w.anzeige !== "keine"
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
            onWidthChanged: leiste.messeGleich()
            onHeightChanged: leiste.messeGleich()
            onImplicitWidthChanged: leiste.neueWunschlaenge()
            onImplicitHeightChanged: leiste.neueWunschlaenge()
            anchors.fill: parent
            anchors.leftMargin: leiste.hochkant ? 0 : start.width + (leiste.guss && !leiste.zweit ? 0 : 6)
            anchors.rightMargin: leiste.hochkant ? 0 : zeigt.width + (leiste.lage.rand.includes("r") && !leiste.frei ? 0 : leiste.endluft)
            anchors.topMargin: !leiste.hochkant ? 0 : leiste.frei ? Math.max(8, leiste.endluft) : leiste.lage.rand.includes("o") ? 0 : leiste.endluft
            anchors.bottomMargin: leiste.hochkant ? start.height + (leiste.guss ? 0 : 4) : 0
            flow: leiste.hochkant ? GridLayout.TopToBottom : GridLayout.LeftToRight
            rows: leiste.hochkant ? -1 : 1
            columns: leiste.hochkant ? 1 : -1
            rowSpacing: leiste.hochkant ? (leiste.guss ? 0 : 4) + leiste.w.knopfabstand : 0
            columnSpacing: leiste.w.knopfabstand + (leiste.guss ? 0 : leiste.skin.symbole.form === "glanz" ? 5 : 2)

            Suche {
                visible: leiste.l.suche !== "keine" && !leiste.hochkant && !leiste.zweit
                skin: leiste.skin
                fest: leiste.fest
                Layout.fillHeight: true
            }

            // In der zweiten Leiste steht vorn, welches Programm gerade an der Reihe ist.
            Schrift {
                visible: leiste.zweit && !leiste.hochkant
                Layout.leftMargin: 8
                Layout.maximumWidth: leiste.width / 3
                text: K.vorn
                elide: Text.ElideRight
                color: leiste.l.text
                font.pixelSize: 14
                font.weight: Font.DemiBold
            }
            Item { visible: leiste.w.ausrichtung === "mitte"; Layout.fillWidth: !leiste.hochkant; Layout.fillHeight: leiste.hochkant }
            Repeater {
                id: reihe
                model: leiste.zweit ? 0 : K.leiste
                onCountChanged: { leiste.geordnet = false; ordnung.restart(); leiste.messeGleich(); }
                delegate: Symbol {
                    visible: index < leiste.passen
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
                visible: leiste.passen < reihe.count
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
                    visible: passend.length > 0 && mitte.passt && !leiste.zweit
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
                model: leiste.zweit ? 0 : K.ablage
                delegate: AblageFeld {
                    skin: leiste.skin
                    hochkant: leiste.hochkant
                    dicke: leiste.dicke
                    eng: leiste.eng
                    fest: leiste.fest
                    guss: leiste.guss
                    visible: index < leiste.a.anzahl
                    onEinsetzen: K.fuegeEin(index)
                }
            }

            // ------------------------------------------------ Läuft eine Aufnahme, steht hier die Zeit; ein Klick beendet sie.
            Item {
                id: film
                readonly property bool schreibt: Film.stand.lage === "schreibt"
                visible: Film.stand.lage === "laeuft" || schreibt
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
                visible: s.an || s.knopf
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
                MouseArea { id: kimaus; anchors.fill: parent; hoverEnabled: true; onClicked: K.zeige("ki") }
                Hinweis { wo: kiknopf; zeigen: kimaus.containsMouse; text: "KI: " + kiknopf.s.stufenname + (kiknopf.s.laeuft.length ? ", läuft gerade" : "") }
            }

            // ------------------------------------------------ Infobereich
            Repeater {
                model: leiste.geteilt === leiste.zweit ? K.info : 0
                delegate: Item {
                    id: eintrag
                    required property var model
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

            // ------------------------------------------------ Netz, Ton, Akku
            Item {
                id: lagebild
                visible: leiste.geteilt === leiste.zweit
                readonly property var s: K.system
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : lagereihe.implicitWidth + 24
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
                    flow: leiste.hochkant ? Grid.TopToBottom : Grid.LeftToRight
                    columns: leiste.hochkant ? 1 : 5
                    spacing: 9
                    Bild { width: 19; height: 19; farbe: leiste.l.text; zeichen: ({ wlan: "wlan", kabel: "kabel" })[lagebild.s.netzart] || "keinnetz" }
                    Bild { width: 19; height: 19; farbe: leiste.l.text; zeichen: lagebild.s.stumm || lagebild.s.ton <= 0 ? "stumm" : lagebild.s.ton < 50 ? "leise" : "ton" }
                    Item {
                        visible: lagebild.s.akku >= 0
                        width: 21; height: 19
                        Bild { width: 21; height: 21; y: -1; farbe: leiste.l.text; zeichen: "akku" }
                        Rectangle {
                            x: 3.5; y: 7.5; height: 4.5; radius: 1
                            width: Math.max(1, 11.5 * lagebild.s.akku / 100)
                            color: lagebild.s.akku <= 15 && !lagebild.s.laedt ? "#ff6a3d" : leiste.l.text
                        }
                        Bild { visible: lagebild.s.laedt; width: 13; height: 13; x: 4; y: -5; farbe: leiste.l.akzent; zeichen: "blitz"; strich: 2.6 }
                    }
                    Schrift { visible: leiste.w.akkuprozent && lagebild.s.akku >= 0; text: lagebild.s.akku + " %"; color: leiste.l.text; font.pixelSize: leiste.hochkant ? 11 : 13 }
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
                    onWheel: e => K.setzeTon(lagebild.s.ton + (e.angleDelta.y > 0 ? 4 : -4))
                }
                Hinweis {
                    wo: lagebild
                    zeigen: lagemaus.containsMouse && K.modus === ""
                    text: (lagebild.s.netz ? "Verbunden mit " + lagebild.s.netz : "Kein Netz") + (lagebild.s.ton >= 0 ? "\nTon " + (lagebild.s.stumm ? "aus" : lagebild.s.ton + " %") : "")
                        + (lagebild.s.akku >= 0 ? "\nAkku " + lagebild.s.akku + " %" + (lagebild.s.akkutext ? ", " + lagebild.s.akkutext : "") : "")
                }
            }

            // ------------------------------------------------ Uhr
            Item {
                id: uhr
                visible: leiste.geteilt === leiste.zweit
                readonly property bool einzeilig: leiste.zweit && !leiste.hochkant && leiste.dicke < 38 && leiste.w.uhrdatum !== "aus"
                property date jetzt: new Date()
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
                Column {
                    id: zeit
                    anchors.centerIn: parent
                    Schrift {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: (uhr.einzeilig ? uhr.jetzt.toLocaleDateString(Qt.locale("de_DE"), leiste.w.uhrdatum === "wochentag" ? "ddd, d. MMM" : "dd.MM.yyyy") + "   " : "") + Qt.formatTime(uhr.jetzt, leiste.w.sekunden ? "HH:mm:ss" : "HH:mm")
                        color: leiste.l.text
                        font.pixelSize: Math.round((leiste.dicke < 44 ? 13 : leiste.guss ? 16 : 15) * leiste.w.uhrgroesse / 100)
                    }
                    Schrift {
                        visible: leiste.dicke >= 38 && leiste.w.uhrdatum !== "aus"
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: leiste.w.uhrdatum === "wochentag" ? uhr.jetzt.toLocaleDateString(Qt.locale("de_DE"), "ddd, d. MMM") : Qt.formatDate(uhr.jetzt, leiste.hochkant && leiste.dicke < 76 ? "dd.MM." : "dd.MM.yyyy")
                        color: leiste.l.text
                        font.pixelSize: Math.round((leiste.dicke < 44 ? 11 : 12) * leiste.w.uhrgroesse / 100)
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
