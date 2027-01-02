import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import "Lupe.js" as Lupe

Item {
    id: symbol

    required property var model
    required property int index
    property var skin: null
    property bool hochkant: false
    property int dicke: 44
    property bool nummeriert: false
    property var spalt: ({ links: 0, rechts: 0, oben: 0, unten: 0 })    // Abstand der Leiste zum Bildschirmrand

    property string seite: "unten"      // Bildschirmseite der Leiste
    property real zeigerort: 0          // Maus entlang der Leiste, für die Lupe
    property real kraft: 0              // 0 bis 1: wie weit die Lupe schon offen ist
    property string fest: ""            // Seite, aus der die Knöpfe herauswachsen; leer bei schwebender Leiste

    property bool guss: false           // Leiste aus einem Guss: Das Feld des aktiven Programms zeichnet die Leiste selbst.
    property real fuge: 0
    property var vorschau: null         // Fensterbilder unter der Maus; null, wenn sie abgeschaltet sind
    property point geburt: Qt.point(-99, -99)
    Component.onCompleted: geburt = K.mausort()
    property var vorschaufenster: vorschau      // dieselben für einen Klick

    readonly property var s: skin ? skin.symbole : null
    readonly property var w: skin ? skin.werte : null
    readonly property real leuchten: w ? w.leuchten / 100 : 0
    readonly property real plastik: w ? w.glanz / 100 : 0
    readonly property int dauer: w ? Math.round(1.6 * w.tempo) : 160
    readonly property bool offen: model.offen
    readonly property bool aktiv: model.aktiv
    readonly property bool glanz: s !== null && s.form === "glanz"
    readonly property bool kachel: s !== null && s.form === "kachel"
    readonly property bool ausProgramm: w !== null && w.leuchtfarbe === "programm"
    readonly property color ton: ausProgramm ? kraeftig((K.bildstand, K.ton(model.bild))) : (skin ? skin.leiste.akzent : "gray")
    readonly property int groesse: s ? Math.min(s.groesse, dicke - (glanz ? 18 : 10)) : 24

    function kraeftig(c) {
        // Graue Symbole leuchten in der Akzentfarbe des Skins.
        if (c.hsvSaturation < .18) {
            return skin.leiste.akzent;
        }
        return Qt.hsva(c.hsvHue, Math.min(1, c.hsvSaturation * 1.15), Math.max(.8, c.hsvValue), 1);
    }

    // Endet ein Programm unter der Maus, meldet die Maus kein Verlassen mehr. Deshalb räumt der Knopf selbst auf.
    readonly property var nummern: model.fenster
    onNummernChanged: if (vorschaufenster && vorschaufenster.wo === symbol) vorschaufenster.erneuere(nummern)
    Component.onDestruction: if (vorschaufenster && vorschaufenster.wo === symbol) vorschaufenster.zu()

    signal druecken()
    signal gezogen(real x, real y)
    readonly property bool istProgramm: true
    readonly property real laenge: (hochkant ? Layout.preferredHeight : Layout.preferredWidth) + (getrennt ? 13 : 0)
    readonly property real einzeln: hochkant ? laenge : knopfbreite + (w && w.titel ? w.titelbreite + 12 : 0)      // höchstens so breit wird der Knopf eines einzelnen Fensters

    readonly property bool mitTitel: !hochkant && w !== null && w.titel && (w.titelwann === "alle" || offen && (w.titelwann === "offen" || aktiv))
    readonly property bool ruhig: Thema.dauer === 0
    readonly property bool getrennt: model.neben && w !== null && w.offentrennen
    readonly property string effekt: ruhig || !w ? "keiner" : w.mauseffekt
    readonly property bool drauf: zeiger.containsMouse && !zeiger.pressed
    readonly property bool huepft: !ruhig && w !== null && (model.startet && w.starthuepfen || model.ruft && w.ruf === "huepfen")
    readonly property var lupe: effekt === "lupe" && kraft > 0
        ? Lupe.mass((hochkant ? y : x) + knopfmass / 2, knopfmass, bildmass, zeigerort, w.lupenweite, 1 + (w.lupenstaerke / 100 - 1) * kraft, lupenrand[0], lupenrand[1]) : Lupe.aus
    property var lupenrand: [-1e5, 1e5]     // so weit dürfen die Bilder auseinanderrücken
    // So weit ragt das vergrößerte Bild über die Leiste hinaus; Texte und Fensterbilder halten Abstand.
    readonly property int ueber: w !== null && (effekt === "lupe" || effekt === "wachsen") ? Math.max(0, bildmass * (w.lupenstaerke / 100 - 1) - (dicke - bildmass) / 2) : 0
    readonly property int bildmass: koerper.g + (kachel ? 10 : 0)
    readonly property int knopfmass: hochkant ? height : knopfbreite
    z: lupe.gross > 1.02 ? 1 : 0
    readonly property int knopfbreite: Math.round((glanz ? groesse + (guss ? 18 : 12) : Math.max(groesse + 26, 52)) * (w ? w.knopfbreite / 100 : 1))
    Layout.preferredWidth: hochkant ? dicke : knopfbreite + (mitTitel ? Math.min(Math.ceil(mass.advanceWidth) + 2, w.titelbreite) + 12 : 0)
    Layout.leftMargin: getrennt && !hochkant ? 13 : 0
    Layout.topMargin: getrennt && hochkant ? 13 : 0
    Rectangle {
        visible: symbol.getrennt
        color: symbol.skin ? Qt.alpha(symbol.skin.leiste.text, .4) : "gray"
        x: symbol.hochkant ? parent.width * .2 : -7
        y: symbol.hochkant ? -7 : parent.height * .2
        width: symbol.hochkant ? parent.width * .6 : 1
        height: symbol.hochkant ? 1 : parent.height * .6
    }
    Layout.preferredHeight: hochkant ? groesse + (s && s.beschriftung ? 22 + Math.round(16 * Thema.mass) : 22) : dicke
    Layout.fillHeight: !hochkant
    Layout.fillWidth: hochkant

    Accessible.role: Accessible.Button
    Accessible.name: model.name
    Accessible.onPressAction: druecken()

    // Feld hinter dem Symbol, bis an den Bildschirmrand
    Lasche {
        visible: symbol.s !== null && (!symbol.glanz || symbol.guss)
        anchors.fill: parent
        anchors.margins: symbol.fest === "" ? 4 : 0
        fest: symbol.fest
        ecke: symbol.guss || !symbol.s ? 0 : symbol.fest === "" ? Math.max(6, Math.min(symbol.s.radius, 16)) : Math.min(symbol.s.radius, 16)
        farbe: {
            if (!symbol.s || !symbol.skin) return "transparent";
            const feld = symbol.s.feld && (symbol.aktiv && !symbol.guss || (symbol.w.anzeige === "feld" && symbol.offen));
            if (feld) return zeiger.containsMouse ? Qt.tint(symbol.s.feld, Qt.alpha(symbol.skin.leiste.text, .08)) : symbol.s.feld;
            return Qt.alpha(symbol.skin.leiste.text, zeiger.pressed ? .16 : zeiger.containsMouse ? .10 : 0);
        }
    }

    // Lichtkegel von unten
    Shape {
        id: kegel
        visible: symbol.leuchten > 0 && symbol.offen && (symbol.fest === "u" || !symbol.glanz)
        opacity: Math.min(1, symbol.leuchten * (symbol.aktiv ? (symbol.guss ? 1 : .9) : symbol.guss ? .6 : .4))
        Behavior on opacity { NumberAnimation { duration: symbol.dauer; easing.type: Easing.InOutQuad } }
        anchors.bottom: parent.bottom
        anchors.horizontalCenter: parent.horizontalCenter
        width: parent.width * 1.5
        height: parent.height
        ShapePath {
            strokeWidth: -1
            fillGradient: RadialGradient {
                centerX: kegel.width / 2; centerY: kegel.height
                focalX: centerX; focalY: centerY
                centerRadius: kegel.width / 2
                GradientStop { position: 0; color: symbol.ton }
                GradientStop { position: .45; color: Qt.alpha(symbol.ton, Math.min(1, .42 * Math.max(1, symbol.leuchten))) }
                GradientStop { position: 1; color: Qt.alpha(symbol.ton, 0) }
            }
            startX: 0; startY: 0
            PathLine { x: kegel.width; y: 0 }
            PathLine { x: kegel.width; y: kegel.height }
            PathLine { x: 0; y: kegel.height }
        }
    }

    // Glastaste: Sie steckt im Bildschirmrand und fährt heraus, wenn das Programm offen ist oder die Maus kommt.
    Item {
        id: taste
        visible: symbol.glanz && !symbol.guss
        readonly property int raus: (symbol.hochkant ? symbol.dicke : symbol.height)
                                    - (symbol.fest === "" ? 12 : symbol.offen ? 5 : 13) + (zeiger.containsMouse && symbol.fest !== "" ? 3 : 0) - (zeiger.pressed ? 2 : 0)
        property real lang: raus
        Behavior on lang { NumberAnimation { duration: symbol.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
        width: symbol.hochkant ? lang : symbol.width
        height: symbol.hochkant ? symbol.height - 4 : lang
        x: symbol.fest === "r" ? symbol.width - width : symbol.fest === "l" || !symbol.hochkant ? 0 : (symbol.width - width) / 2
        y: symbol.fest === "u" ? symbol.height - height : symbol.fest === "o" || symbol.hochkant ? 0 : (symbol.height - height) / 2

        Repeater {
            model: taste.visible ? 5 : 0
            Lasche {
                required property int index
                x: -index - 1; y: symbol.fest === "o" ? 0 : -index
                width: parent.width + 2 * index + 2
                height: parent.height + index + (symbol.fest === "o" ? 3 : 0)
                fest: symbol.fest
                ecke: symbol.s.radius + index
                farbe: Qt.rgba(0, 0, 0, Math.min(1, .0011 * symbol.w.kachelschatten))
            }
        }
        Lasche {
            anchors.fill: parent
            fest: symbol.fest
            ecke: symbol.s ? symbol.s.radius : 0
            verlauf: Gradient {
                GradientStop { position: 0; color: Qt.lighter(Qt.tint("#3a4b58", Qt.alpha(symbol.ton, symbol.offen ? .42 : .16)), 1 + .3 * symbol.plastik) }
                GradientStop { position: .48; color: Qt.tint("#24313b", Qt.alpha(symbol.ton, symbol.offen ? .34 : .10)) }
                GradientStop { position: .52; color: Qt.darker(Qt.tint("#24313b", Qt.alpha(symbol.ton, symbol.offen ? .34 : .10)), 1 + .16 * symbol.plastik) }
                GradientStop { position: 1; color: Qt.tint("#121b22", Qt.alpha(symbol.ton, symbol.offen ? .5 : .08)) }
            }
            rand: Qt.rgba(1, 1, 1, Math.min(1, (zeiger.containsMouse ? .42 : .24) * symbol.plastik))
            randbreite: 1
            // Licht, das vom Bildschirmrand in die Taste scheint
            Shape {
                id: glut
                visible: symbol.offen && symbol.leuchten > 0
                opacity: Math.min(1, symbol.leuchten * (symbol.aktiv ? 1 : .55))
                anchors.fill: parent
                ShapePath {
                    strokeWidth: -1
                    fillGradient: RadialGradient {
                        centerX: symbol.fest === "l" ? 0 : symbol.fest === "r" ? glut.width : glut.width / 2
                        centerY: symbol.hochkant ? glut.height / 2 : symbol.fest === "o" ? 0 : glut.height
                        focalX: centerX; focalY: centerY
                        centerRadius: Math.max(glut.width, 40) * .8
                        GradientStop { position: 0; color: Qt.alpha(Qt.lighter(symbol.ton, 1.25), .95) }
                        GradientStop { position: .4; color: Qt.alpha(symbol.ton, .4) }
                        GradientStop { position: 1; color: Qt.alpha(symbol.ton, 0) }
                    }
                    startX: 0; startY: 0
                    PathLine { x: glut.width; y: 0 }
                    PathLine { x: glut.width; y: glut.height }
                    PathLine { x: 0; y: glut.height }
                }
            }
            // Lichtkante an der Stirn der Taste
            Rectangle {
                visible: symbol.fest !== "o"
                y: 1
                x: parent.ecke * .8
                width: parent.width - 2 * x
                height: 1.5
                radius: 1
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "transparent" }
                    GradientStop { position: .3; color: Qt.rgba(1, 1, 1, Math.min(1, .85 * symbol.plastik)) }
                    GradientStop { position: .7; color: Qt.rgba(1, 1, 1, Math.min(1, .7 * symbol.plastik)) }
                    GradientStop { position: 1; color: "transparent" }
                }
            }
        }
    }

    Item {
        id: koerper
        readonly property int g: symbol.glanz ? Math.round(symbol.groesse * (symbol.guss ? .74 : .68)) : symbol.groesse
        readonly property real spiegel: symbol.w && !symbol.hochkant && symbol.fest === "u" ? symbol.w.spiegelung / 100 : 0
        readonly property real auf: symbol.drauf && symbol.effekt === "heben" ? 3 : 0
        // Weg vom Bildschirmrand
        readonly property int wx: symbol.seite === "links" ? 1 : symbol.seite === "rechts" ? -1 : 0
        readonly property int wy: symbol.seite === "unten" ? -1 : symbol.seite === "oben" ? 1 : 0
        property real sprung: 0
        transform: Translate {
            x: koerper.wx * koerper.sprung + (symbol.hochkant ? 0 : symbol.lupe.weiter)
            y: koerper.wy * koerper.sprung + (symbol.hochkant ? symbol.lupe.weiter : 0)
        }
        transformOrigin: symbol.effekt === "lupe" || symbol.effekt === "wachsen"
            ? ({ unten: Item.Bottom, oben: Item.Top, links: Item.Left, rechts: Item.Right })[symbol.seite] : Item.Center
        SequentialAnimation {
            running: symbol.huepft
            loops: Animation.Infinite
            onRunningChanged: if (!running) koerper.sprung = 0
            NumberAnimation { target: koerper; property: "sprung"; to: symbol.dicke * .34; duration: 300; easing.type: Easing.OutQuad }
            NumberAnimation { target: koerper; property: "sprung"; to: 0; duration: 300; easing.type: Easing.InQuad }
            PauseAnimation { duration: symbol.model.startet ? 60 : 900 }
        }
        SequentialAnimation {
            id: einsprung
            NumberAnimation { target: koerper; property: "sprung"; to: symbol.dicke * .2; duration: 130; easing.type: Easing.OutQuad }
            NumberAnimation { target: koerper; property: "sprung"; to: 0; duration: 260; easing.type: Easing.OutBounce }
        }
        SequentialAnimation {
            id: wackler
            NumberAnimation { target: koerper; property: "rotation"; to: -10; duration: 70 }
            NumberAnimation { target: koerper; property: "rotation"; to: 9; duration: 110 }
            NumberAnimation { target: koerper; property: "rotation"; to: -5; duration: 90 }
            NumberAnimation { target: koerper; property: "rotation"; to: 0; duration: 80 }
        }
        Connections {
            target: symbol
            function onDraufChanged() {
                if (!symbol.drauf || symbol.huepft) return;
                if (symbol.effekt === "huepfen") einsprung.restart();
                else if (symbol.effekt === "wackeln") wackler.restart();
            }
        }
        Behavior on y { NumberAnimation { duration: symbol.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
        width: g
        height: g
        x: symbol.mitTitel ? (symbol.knopfbreite - g) / 2 : taste.visible ? taste.x + (taste.width - g) / 2 : (symbol.width - g) / 2
        y: taste.visible ? taste.y + (taste.height - g) / 2 - (symbol.fest === "u" ? 1 : 0)
                        : (symbol.height - g - (beschriftung.visible ? 18 : 0)) / 2 - (spiegel > 0 ? 6 : 0) + (zeiger.pressed ? 1 : 0) - (symbol.guss ? auf : 0)
        scale: symbol.effekt === "lupe" ? symbol.lupe.gross : symbol.effekt === "wachsen" ? (symbol.drauf ? symbol.w.lupenstaerke / 100 : 1)
               : symbol.effekt === "heben" && !taste.visible && symbol.drauf ? 1.08 : 1
        Behavior on scale { enabled: symbol.effekt !== "lupe"; NumberAnimation { duration: symbol.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
        Rectangle {
            visible: symbol.kachel
            anchors.fill: parent
            anchors.margins: -5
            radius: symbol.s ? symbol.s.radius : 0
            color: "#ffffff"
        }
        Bild {
            anchors.fill: parent
            readonly property string art: !symbol.w ? "bunt" : symbol.w.symbolfarbe
            readonly property string zusatz: art === "grau" || art === "ruhegrau" && !symbol.offen ? "/grau" : art === "einfarbig" ? "/" + hex(symbol.skin.leiste.text) : ""
            source: (K.bildstand, K.bild(symbol.model.bild)) + zusatz
            // Große Symbole gleich groß laden, damit sie unter der Lupe scharf bleiben
            readonly property real mal: symbol.effekt === "lupe" || symbol.effekt === "wachsen" ? symbol.w.lupenstaerke / 100 : 1
            sourceSize: Qt.size(Math.round(width * mal), Math.round(height * mal))
            mipmap: mal > 1
        }
        Image {
            visible: koerper.spiegel > 0
            y: parent.height + 2 + koerper.auf * 2 * (symbol.guss ? 1 : 0)
            Behavior on y { NumberAnimation { duration: symbol.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
            width: parent.width; height: parent.height
            opacity: koerper.spiegel
            sourceSize: Qt.size(width, height)
            source: visible ? (K.bildstand, K.bild(symbol.model.bild)).replace("/symbol/", "/spiegel/") : ""
        }
    }

    TextMetrics { id: mass; font: titel.font; text: titel.text }
    Text {
        id: titel
        style: symbol.glanz ? Text.Outline : Text.Normal
        styleColor: Qt.rgba(0, 0, 0, .55)
        visible: symbol.mitTitel
        x: symbol.knopfbreite - 4
        width: symbol.width - x - 10
        anchors.verticalCenter: parent.verticalCenter
        text: symbol.w && symbol.w.titelwas === "programm" ? symbol.model.name : symbol.model.titel || symbol.model.name
        textFormat: Text.PlainText
        elide: Text.ElideRight
        color: symbol.skin ? symbol.skin.leiste.text : "black"
        font.family: Thema.schriftart
        font.pixelSize: Math.round(13 * Thema.mass)
    }
    Fuge { visible: symbol.guss && staerke > 0; liegend: symbol.hochkant; farbe: symbol.skin ? symbol.skin.leiste.text : "white"; staerke: symbol.fuge * (symbol.glanz ? .9 : .45)
           x: symbol.hochkant ? 0 : parent.width - 1; y: symbol.hochkant ? parent.height - 1 : 0 }

    Text {
        textFormat: Text.PlainText
        id: beschriftung
        visible: symbol.s !== null && symbol.s.beschriftung && symbol.hochkant
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 4; bottomMargin: 8 }
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
        text: symbol.model.name
        color: symbol.skin ? symbol.skin.leiste.text : "black"
        font.family: Thema.schriftart
        font.pixelSize: Math.round(12 * Thema.mass)
    }

    // Nummer für Win+1 bis Win+9
    Rectangle {
        visible: symbol.nummeriert && symbol.index < 9
        x: koerper.x + koerper.width - width / 2
        y: Math.max(2, koerper.y - 4)
        width: 20; height: 20
        radius: symbol.s && symbol.s.radius ? 6 : 0
        color: symbol.skin ? symbol.skin.tipp.knopf : "black"
        Text {
            textFormat: Text.PlainText
            anchors.centerIn: parent
            text: symbol.index + 1
            color: symbol.skin ? symbol.skin.tipp.knopftext : "white"
            font.family: Thema.schriftart
            font.pixelSize: 13
            font.weight: Font.Bold
        }
    }

    // Das Programm möchte etwas
    Rectangle {
        visible: symbol.model.ruft && (symbol.w.ruf === "punkt" || symbol.ruhig)
        x: koerper.x + koerper.width - 7
        y: koerper.y - 3
        width: 11; height: 11; radius: 6
        color: "#ff6a3d"
        border.color: "white"
    }

    // Ruft ein Programm, leuchtet auf Wunsch der ganze Knopf
    Rectangle {
        id: ruflicht
        anchors.fill: parent
        z: -1
        color: "#ff6a3d"
        visible: symbol.model.ruft && symbol.w !== null && symbol.w.ruf === "leuchten" && !symbol.ruhig
        SequentialAnimation on opacity {
            running: ruflicht.visible       // bloßes visible meint den ganzen Knopf, und die Leiste zeichnete ohne Ende neu
            loops: Animation.Infinite
            NumberAnimation { from: .15; to: .7; duration: 700; easing.type: Easing.InOutSine }
            NumberAnimation { from: .7; to: .15; duration: 700; easing.type: Easing.InOutSine }
        }
    }

    // Zahl der Fenster
    Rectangle {
        visible: symbol.w !== null && symbol.w.fensterzahl && symbol.model.fenster.length > 1 && !symbol.nummeriert
        x: koerper.x + koerper.width - width * .6
        y: koerper.y + koerper.height - height * .8
        width: Math.max(16, anzahl.implicitWidth + 8); height: 16
        radius: symbol.s && symbol.s.radius ? 8 : 0
        color: symbol.skin ? symbol.skin.tipp.knopf : "black"
        Text {
            textFormat: Text.PlainText
            id: anzahl
            anchors.centerIn: parent
            text: symbol.model.fenster.length
            color: symbol.skin ? symbol.skin.tipp.knopftext : "white"
            font.family: Thema.schriftart
            font.pixelSize: 11
            font.weight: Font.Bold
        }
    }

    // Punkte für offene Programme: einer, oder einer je Fenster
    Grid {
        visible: symbol.offen && symbol.w !== null && (symbol.w.anzeige === "punkt" || symbol.w.anzeige === "punkte")
        columns: symbol.hochkant ? 1 : 99
        spacing: 3
        x: symbol.seite === "links" ? 2 : symbol.seite === "rechts" ? symbol.width - width - 2 : (symbol.mitTitel ? (symbol.knopfbreite - width) / 2 : (symbol.width - width) / 2) + symbol.lupe.weiter
        y: symbol.seite === "unten" ? symbol.height - height - 2 : symbol.seite === "oben" ? 2 : (symbol.height - height) / 2 + symbol.lupe.weiter
        Repeater {
            model: symbol.w && symbol.w.anzeige === "punkte" ? Math.min(4, symbol.model.fenster.length) : 1
            Rectangle { width: 5; height: 5; radius: 2.5; color: symbol.skin ? (symbol.aktiv ? symbol.skin.leiste.akzent : symbol.skin.leiste.text) : "gray" }
        }
    }

    // Strich für offene Programme
    Rectangle {
        visible: symbol.offen && symbol.w !== null && symbol.w.anzeige === "strich" && !(symbol.guss && symbol.aktiv)
        readonly property int laenge: (symbol.hochkant ? symbol.height : symbol.width) - (symbol.s && symbol.s.radius ? 18 : 0)
        readonly property int kurz: symbol.guss ? (symbol.model.fenster.length > 1 ? 26 : 16) : symbol.aktiv ? laenge : Math.round(laenge * .5)
        x: symbol.fest === "r" ? symbol.width - width : symbol.hochkant ? (symbol.fest ? 0 : 2) : (symbol.width - width) / 2
        y: symbol.hochkant ? (symbol.height - height) / 2 : symbol.fest === "o" ? 0 : symbol.height - height
        width: symbol.hochkant ? 3 : kurz
        height: symbol.hochkant ? kurz : 3
        radius: symbol.s && symbol.s.radius ? 2 : 0
        color: symbol.leuchten > 0 ? "#ffffff" : (symbol.skin ? symbol.skin.leiste.akzent : "gray")
        Behavior on width { NumberAnimation { duration: symbol.dauer; easing.type: Easing.InOutQuad } }
    }

    MouseArea {
        id: zeiger
        anchors.fill: parent
        anchors.leftMargin: symbol.hochkant ? -symbol.spalt.links : 0
        anchors.rightMargin: symbol.hochkant ? -symbol.spalt.rechts : 0
        anchors.topMargin: symbol.hochkant ? 0 : -symbol.spalt.oben
        anchors.bottomMargin: symbol.hochkant ? 0 : -symbol.spalt.unten
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
        Rad { id: rad }
        onWheel: e => {
            if (symbol.w.radprogramm === "nichts" || !symbol.offen) { e.accepted = false; return; }
            const n = rad.rasten(e);
            if (n) K.radProgramm(symbol.index, n);
        }
        onContainsMouseChanged: {
            if (!symbol.vorschau) {
                if (symbol.vorschaufenster && !containsMouse) symbol.vorschaufenster.verlasse(symbol);
                return;
            }
            // Erscheint ein Knopf unter der ruhenden Maus, hat niemand auf ihn gezeigt.
            if (containsMouse && Math.hypot(K.mausort().x - symbol.geburt.x, K.mausort().y - symbol.geburt.y) < 3) return;
            if (containsMouse && K.modus === "") symbol.vorschau.zeige(symbol, symbol.nummern);
            else if (containsMouse) symbol.vorschau.zu();
            else symbol.vorschau.verlasse(symbol);
        }
        // Erst nach einem deutlichen Ruck gilt es als Ziehen, damit ein zittriger Klick ein Klick bleibt.
        property point los
        property bool zieht: false
        preventStealing: true
        onPressed: e => { los = Qt.point(e.x, e.y); zieht = false; }
        onPositionChanged: e => {
            if (!(pressedButtons & Qt.LeftButton)) return;
            if (!zieht && !symbol.w.leistenfest && Math.abs(symbol.hochkant ? e.y - los.y : e.x - los.x) > 16) {
                zieht = true;
                if (symbol.vorschau) symbol.vorschau.zu();
            }
            if (zieht) symbol.gezogen(e.x, e.y);
        }
        onClicked: ereignis => {
            if (zieht) { zieht = false; return; }
            const bilderstattklick = ereignis.button === Qt.LeftButton && symbol.vorschaufenster && symbol.offen
                && (symbol.model.fenster.length > 1 ? symbol.w.klickmehrere === "vorschau" : symbol.aktiv && symbol.w.klickaktiv === "vorschau");
            if (symbol.vorschau && !bilderstattklick) symbol.vorschau.zu();
            if (ereignis.button === Qt.LeftButton) {
                if (ereignis.modifiers & Qt.ShiftModifier) K.starte(symbol.model.prog);     // wie in Windows: ein neues Fenster
                else if (bilderstattklick) { K.klappe_zu(); symbol.vorschaufenster.sofort(symbol, symbol.model.fenster); }
                else symbol.druecken();
            } else if (ereignis.button === Qt.MiddleButton) {
                if (symbol.w.mittelklick === "neu") K.starte(symbol.model.prog);
                else if (symbol.w.mittelklick === "zu" && symbol.offen) K.fensterZu(symbol.model.fenster);
                else if (symbol.w.mittelklick === "klein" && symbol.offen) K.fensterKlein(symbol.model.fenster);
            } else {
                symbol.menue();
            }
        }
    }

    Hinweis {
        wo: symbol
        ueber: symbol.ueber
        zeigen: zeiger.containsMouse && !zeiger.pressed && !(symbol.vorschau && (symbol.offen || symbol.vorschau.unterwegs))
        text: symbol.model.name + (symbol.offen && symbol.model.titel !== symbol.model.name ? "\n" + (symbol.model.titelliste.length > 1 ? symbol.model.titelliste.join("\n") : symbol.model.titel) : "")
    }

    function menue() {
        const m = symbol.model, p = symbol.mapToGlobal(0, 0);
        const z = m.titelliste.length > 1 ? m.titelliste.map((t, i) => ({ name: t || m.name, bild: "fenster", tun: () => K.fensterVor(m.fenster[i]) })).concat([{ trenner: true }]) : [];
        const k = m.prog, fenster = m.fenster, i = symbol.index;
        if (!k.startsWith("klasse:")) {
            z.push({ name: m.offen ? "Neues Fenster" : "Öffnen", bild: "plus", tun: () => K.starte(k) });
            z.push({ name: m.fest ? "Von der Leiste lösen" : "An die Leiste anheften", bild: "nadel", tun: () => K.hefteAn(k, !m.fest) });
            if (k.startsWith("rastona-web-"))
                z.push({ name: "Webseite ändern oder entfernen", bild: "zahnrad", tun: () => K.aendereWebseite(k) });
            if (m.fest) {
                z.push({ name: "In der Leiste nach vorn", bild: "zurueck", tun: () => K.verschiebe(k, -1), aktiv: i > 0 });
                z.push({ name: "In der Leiste nach hinten", bild: "vor", tun: () => K.verschiebe(k, 1) });
            }
        }
        if (m.offen) {
            z.push({ name: fenster.length > 1 ? "Alle Fenster schließen" : "Schließen", bild: "zu", tun: () => K.fensterZu(fenster) });
        }
        K.menueGezeigt({ zeilen: z }, p.x, p.y);
    }
}
