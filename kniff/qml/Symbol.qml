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
    readonly property int groesse: s ? Math.min(s.groesse, dicke - 10) : 24

    function kraeftig(c) {
        // Graue Symbole leuchten in der Akzentfarbe des Skins.
        if (c.hsvSaturation < .18) {
            return skin.leiste.akzent;
        }
        return Qt.hsva(c.hsvHue, Math.min(1, c.hsvSaturation * 1.15), Math.max(.8, c.hsvValue), 1);
    }

    signal druecken()

    Layout.preferredWidth: hochkant ? dicke : Math.max(groesse + (glanz ? 16 : 22), 46)
    Layout.preferredHeight: hochkant ? groesse + (s && s.beschriftung ? 38 : 22) : dicke
    Layout.fillHeight: !hochkant
    Layout.fillWidth: hochkant

    Accessible.role: Accessible.Button
    Accessible.name: model.name
    Accessible.onPressAction: druecken()

    // Feld hinter dem Symbol
    Rectangle {
        visible: symbol.s !== null && !symbol.glanz
        anchors.fill: parent
        anchors.margins: symbol.s && symbol.s.radius ? 4 : 0
        radius: symbol.s ? symbol.s.radius : 0
        color: symbol.s && symbol.s.feld && (symbol.aktiv || (symbol.w.anzeige === "feld" && symbol.offen))
               ? symbol.s.feld : zeiger.containsMouse && symbol.skin ? Qt.alpha(symbol.skin.leiste.text, .10) : "transparent"
    }

    // Lichtkegel von unten
    Shape {
        id: kegel
        visible: symbol.leuchten > 0 && symbol.offen
        opacity: Math.min(1, symbol.leuchten * (symbol.aktiv ? 1 : .6))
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

    Item {
        id: koerper
        width: symbol.groesse
        height: symbol.groesse
        x: (symbol.width - width) / 2
        y: (symbol.height - height - (beschriftung.visible ? 18 : 0)) / 2 - (symbol.glanz && symbol.offen ? 5 : 0) + (zeiger.pressed ? 1 : 0)
        Behavior on y { NumberAnimation { duration: symbol.dauer; easing.type: Easing.OutCubic } }

        // weicher Schatten der Glanzkachel
        Repeater {
            model: symbol.glanz ? 6 : 0
            Rectangle {
                required property int index
                anchors.centerIn: parent
                anchors.verticalCenterOffset: 5
                width: parent.width + index * 2 - 2
                height: parent.height + index * 2 - 2
                radius: symbol.s.radius + index
                color: Qt.rgba(0, 0, 0, Math.min(1, .0009 * symbol.w.kachelschatten))
            }
        }
        Rectangle {
            visible: symbol.glanz || symbol.kachel
            anchors.fill: parent
            anchors.margins: symbol.kachel ? -5 : 0
            radius: symbol.s ? symbol.s.radius : 0
            color: symbol.kachel ? "#ffffff" : "transparent"
            gradient: symbol.glanz ? verlauf : null
            Gradient {
                id: verlauf
                GradientStop { position: 0; color: Qt.lighter(Qt.tint("#33414d", Qt.alpha(symbol.ton, .62)), 1 + .35 * symbol.plastik) }
                GradientStop { position: 1; color: Qt.darker(Qt.tint("#1c262e", Qt.alpha(symbol.ton, .50)), 1 + .25 * symbol.plastik) }
            }
        }
        // Lichtkante oben, Schattenkante unten
        Rectangle {
            visible: symbol.glanz
            anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 9; rightMargin: 9 }
            height: 1.5
            radius: 1
            color: Qt.rgba(1, 1, 1, Math.min(1, .8 * symbol.plastik))
        }
        Rectangle {
            visible: symbol.glanz
            anchors.fill: parent
            radius: symbol.s ? symbol.s.radius : 0
            color: "transparent"
            border.color: Qt.rgba(1, 1, 1, Math.min(1, .22 * symbol.plastik))
        }
        Bild {
            anchors.centerIn: parent
            width: Math.round(symbol.glanz ? parent.width * .66 : parent.width)
            height: width
            symbol: symbolname
            readonly property string symbolname: symbol.model.bild
        }
    }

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
        visible: symbol.offen && symbol.w !== null && symbol.w.anzeige === "strich"
        readonly property int laenge: (symbol.hochkant ? symbol.height : symbol.width) - (symbol.s && symbol.s.radius ? 18 : 0)
        readonly property int kurz: symbol.aktiv ? laenge : Math.round(laenge * .5)
        x: symbol.hochkant ? 2 : (symbol.width - width) / 2
        y: symbol.hochkant ? (symbol.height - height) / 2 : symbol.height - height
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
        onClicked: ereignis => {
            if (ereignis.button === Qt.LeftButton) {
                symbol.druecken();
            } else if (ereignis.button === Qt.MiddleButton) {
                K.starte(symbol.model.id);
            } else {
                symbol.menue();
            }
        }
    }

    Hinweis {
        wo: symbol
        zeigen: zeiger.containsMouse && !zeiger.pressed
        text: symbol.model.name + (symbol.offen && symbol.model.titel !== symbol.model.name ? "\n" + (symbol.model.titelliste.length > 1 ? symbol.model.titelliste.join("\n") : symbol.model.titel) : "")
    }

    function menue() {
        const m = symbol.model, p = symbol.mapToGlobal(0, 0);
        const z = m.titelliste.length > 1 ? m.titelliste.map((t, i) => ({ name: t || m.name, bild: "fenster", tun: () => K.fensterVor(m.fenster[i]) })).concat([{ trenner: true }]) : [];
        const k = m.id, fenster = m.fenster, i = symbol.index;
        if (!k.startsWith("klasse:")) {
            z.push({ name: m.offen ? "Neues Fenster" : "Öffnen", bild: "plus", tun: () => K.starte(k) });
            z.push({ name: m.fest ? "Von der Leiste lösen" : "An die Leiste anheften", bild: "nadel", tun: () => K.hefteAn(k, !m.fest) });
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
