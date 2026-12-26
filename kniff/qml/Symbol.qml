import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes

Item {
    id: symbol

    required property var model
    required property int index
    property var skin: null
    property bool hochkant: false
    property int dicke: 44
    property bool nummeriert: false
    property var spalt: ({ links: 0, rechts: 0, oben: 0, unten: 0 })    // Abstand der Leiste zum Bildschirmrand

    property string fest: ""            // Seite, aus der die Knöpfe herauswachsen; leer bei schwebender Leiste

    property bool guss: false           // Leiste aus einem Guss: Das Feld des aktiven Programms zeichnet die Leiste selbst.
    property real fuge: 0
    property var vorschau: null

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
    onNummernChanged: if (vorschau && vorschau.wo === symbol) vorschau.erneuere(nummern)
    Component.onDestruction: if (vorschau && vorschau.wo === symbol) vorschau.zu()

    signal druecken()
    signal gezogen(real x, real y)
    readonly property bool istProgramm: true
    readonly property real laenge: hochkant ? Layout.preferredHeight : Layout.preferredWidth

    readonly property bool mitTitel: !hochkant && offen && w !== null && w.titel
    readonly property int knopfbreite: Math.round((glanz ? groesse + (guss ? 18 : 12) : Math.max(groesse + 26, 52)) * (w ? w.knopfbreite / 100 : 1))
    Layout.preferredWidth: hochkant ? dicke : knopfbreite + (mitTitel ? Math.min(Math.ceil(mass.advanceWidth) + 2, 150) + 12 : 0)
    Layout.preferredHeight: hochkant ? groesse + (s && s.beschriftung ? 38 : 22) : dicke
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
        Behavior on opacity { NumberAnimation { duration: symbol.dauer } }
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
        Behavior on lang { NumberAnimation { duration: symbol.dauer; easing.type: Easing.OutCubic } }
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
        readonly property real auf: zeiger.containsMouse && !zeiger.pressed ? 3 : 0
        Behavior on y { NumberAnimation { duration: symbol.dauer; easing.type: Easing.OutCubic } }
        width: g
        height: g
        x: symbol.mitTitel ? (symbol.knopfbreite - g) / 2 : taste.visible ? taste.x + (taste.width - g) / 2 : (symbol.width - g) / 2
        y: taste.visible ? taste.y + (taste.height - g) / 2 - (symbol.fest === "u" ? 1 : 0)
                        : (symbol.height - g - (beschriftung.visible ? 18 : 0)) / 2 - (spiegel > 0 ? 6 : 0) + (zeiger.pressed ? 1 : 0) - (symbol.guss ? auf : 0)
        scale: !taste.visible && zeiger.containsMouse && !zeiger.pressed ? 1.08 : 1
        Behavior on scale { NumberAnimation { duration: symbol.dauer; easing.type: Easing.OutCubic } }
        Rectangle {
            visible: symbol.kachel
            anchors.fill: parent
            anchors.margins: -5
            radius: symbol.s ? symbol.s.radius : 0
            color: "#ffffff"
        }
        Bild {
            anchors.fill: parent
            symbol: symbolname
            readonly property string symbolname: symbol.model.bild
        }
        Image {
            visible: koerper.spiegel > 0
            y: parent.height + 2 + koerper.auf * 2 * (symbol.guss ? 1 : 0)
            Behavior on y { NumberAnimation { duration: symbol.dauer; easing.type: Easing.OutCubic } }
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
        text: symbol.model.titel || symbol.model.name
        textFormat: Text.PlainText
        elide: Text.ElideRight
        color: symbol.skin ? symbol.skin.leiste.text : "black"
        font.family: Thema.schriftart
        font.pixelSize: 13
    }
    Fuge { visible: symbol.guss && staerke > 0; liegend: symbol.hochkant; farbe: symbol.skin ? symbol.skin.leiste.text : "white"; staerke: symbol.fuge * (symbol.glanz ? .9 : .45)
           x: symbol.hochkant ? 0 : parent.width - 1; y: symbol.hochkant ? parent.height - 1 : 0 }

    Text {
        id: beschriftung
        visible: symbol.s !== null && symbol.s.beschriftung && symbol.hochkant
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 4; bottomMargin: 8 }
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
        text: symbol.model.name
        color: symbol.skin ? symbol.skin.leiste.text : "black"
        font.family: Thema.schriftart
        font.pixelSize: 12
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
        visible: symbol.model.ruft
        x: koerper.x + koerper.width - 7
        y: koerper.y - 3
        width: 11; height: 11; radius: 6
        color: "#ff6a3d"
        border.color: "white"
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
        Behavior on width { NumberAnimation { duration: symbol.dauer } }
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
        onContainsMouseChanged: {
            if (!symbol.vorschau) return;
            if (containsMouse && symbol.offen && K.modus === "") symbol.vorschau.zeige(symbol, symbol.model.fenster);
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
            if (!zieht && Math.abs(symbol.hochkant ? e.y - los.y : e.x - los.x) > 16) {
                zieht = true;
                if (symbol.vorschau) symbol.vorschau.zu();
            }
            if (zieht) symbol.gezogen(e.x, e.y);
        }
        onClicked: ereignis => {
            if (zieht) { zieht = false; return; }
            if (symbol.vorschau) symbol.vorschau.zu();
            if (ereignis.button === Qt.LeftButton) {
                symbol.druecken();
            } else if (ereignis.button === Qt.MiddleButton) {
                if (symbol.w.mittelklick === "neu") K.starte(symbol.model.id);
                else if (symbol.w.mittelklick === "zu" && symbol.offen) K.fensterZu(symbol.model.fenster);
            } else {
                symbol.menue();
            }
        }
    }

    Hinweis {
        wo: symbol
        zeigen: zeiger.containsMouse && !zeiger.pressed && !(symbol.vorschau && symbol.offen)
        text: symbol.model.name + (symbol.offen && symbol.model.titel !== symbol.model.name ? "\n" + (symbol.model.titelliste.length > 1 ? symbol.model.titelliste.join("\n") : symbol.model.titel) : "")
    }

    function menue() {
        const m = symbol.model, p = symbol.mapToGlobal(0, 0);
        const z = m.titelliste.length > 1 ? m.titelliste.map((t, i) => ({ name: t || m.name, bild: "fenster", tun: () => K.fensterVor(m.fenster[i]) })).concat([{ trenner: true }]) : [];
        const k = m.id, fenster = m.fenster, i = symbol.index;
        if (!k.startsWith("klasse:")) {
            z.push({ name: m.offen ? "Neues Fenster" : "Öffnen", bild: "plus", tun: () => K.starte(k) });
            z.push({ name: m.fest ? "Von der Leiste lösen" : "An die Leiste anheften", bild: "nadel", tun: () => K.hefteAn(k, !m.fest) });
            if (k.startsWith("kniff-web-"))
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
