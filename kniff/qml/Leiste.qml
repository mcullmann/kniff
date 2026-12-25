import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import "Tipps.js" as Tipps

Item {
    id: leiste
    required property var lage
    readonly property var skin: K.skin
    readonly property var l: skin.leiste
    readonly property var a: skin.ablage
    readonly property var w: skin.werte
    readonly property bool hochkant: lage.seite === "links" || lage.seite === "rechts"
    readonly property int dicke: hochkant ? kasten.width : kasten.height
    readonly property int dauer: Math.round(1.6 * w.tempo)
    readonly property var tipps: K.tippsAn ? Tipps.passende(K.gelernt, K.fensterzahl) : []
    // Reicht der Platz nicht, werden zuerst die Texte der Ablage kürzer.
    readonly property bool eng: kasten.width < 1500
    // Bei einer schwebenden Leiste bleibt ringsum ein Spalt. Er gehört zum nächsten Knopf: Wer die Maus
    // ganz an den Rand oder in die Ecke schiebt, trifft trotzdem.
    readonly property var spalt: ({
        links: lage.seite === "rechts" ? 0 : kasten.x, rechts: lage.seite === "links" ? 0 : width - kasten.x - kasten.width,
        oben: lage.seite === "unten" ? 0 : kasten.y, unten: lage.seite === "oben" ? 0 : height - kasten.y - kasten.height })

    // Schatten, Milchglas, Farbe und Lichtkante in einem Bild
    Image {
        anchors.fill: parent
        source: leiste.lage.stand > 1 ? "image://kniff/leiste/" + leiste.lage.stand : ""
        cache: false
    }

    // Licht aus der Ecke: Es verbindet den Bildschirmrand mit dem Startknopf, solange die Maus auf ihm liegt.
    Lichtecke {
        z: 1
        visible: leiste.l.schwebend && opacity > 0
        opacity: startmaus.containsMouse ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: leiste.dauer } }
        weite: leiste.dicke + 30
        farbe: leiste.skin.startknopf[1]
        x: leiste.lage.seite === "rechts" ? leiste.width : 0
        y: leiste.lage.seite === "unten" ? leiste.height : 0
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
            anchors.margins: 2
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
            readonly property real ecke: Math.max(0, Math.min(leiste.l.radius, kasten.height / 2, kasten.width / 2) - 2)
        }

        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            onClicked: e => {
                K.klappe_zu();
                if (e.button === Qt.RightButton) {
                    const p = mapToGlobal(e.x, e.y);
                    K.menueGezeigt({ zeilen: [
                        { name: "Skin wählen …", bild: "pinsel", tun: "skins" },
                        { name: "Tastaturkarte", bild: "tastatur", tun: "karte" },
                        { name: "Trick-Sammlung", bild: "stern", tun: "tricks" },
                        { trenner: true },
                        { name: "Lerntipps zeigen", bild: "tipp", haken: K.tippsAn, tun: () => K.tippsAn = !K.tippsAn },
                        { name: "Alle Lerntipps noch einmal", bild: "neustart", tun: () => { K.gelernt = []; K.tippsAn = true; } }
                    ] }, p.x, p.y);
                }
            }
        }

        GridLayout {
            id: raster
            anchors.fill: parent
            anchors.leftMargin: leiste.hochkant ? 0 : Math.min(leiste.l.radius / 2, 12)
            anchors.rightMargin: anchors.leftMargin
            anchors.topMargin: leiste.hochkant ? Math.min(leiste.l.radius / 2, 12) : 0
            anchors.bottomMargin: anchors.topMargin
            flow: leiste.hochkant ? GridLayout.TopToBottom : GridLayout.LeftToRight
            rows: leiste.hochkant ? -1 : 1
            columns: leiste.hochkant ? 1 : -1
            rowSpacing: leiste.hochkant ? 4 : 0
            columnSpacing: 4

            Item {
                id: start
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : Math.min(leiste.dicke, 76)
                Layout.preferredHeight: leiste.hochkant ? Math.min(leiste.dicke, 76) : leiste.dicke
                Accessible.role: Accessible.Button
                Accessible.name: "Start"
                Accessible.onPressAction: K.zeige("start")
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: leiste.skin.symbole.radius ? 5 : 0
                    radius: leiste.skin.symbole.radius
                    color: Qt.alpha(leiste.l.text, startmaus.containsMouse || K.modus === "start" ? .13 : 0)
                }
                Bild {
                    anchors.centerIn: parent
                    width: Math.min(Math.round(leiste.dicke * .52), 34)
                    height: width
                    source: "image://kniff/start/" + hex(leiste.skin.startknopf[0]) + "/" + hex(leiste.skin.startknopf[1])
                }
                MouseArea {
                    id: startmaus
                    anchors.fill: parent
                    anchors.leftMargin: leiste.lage.seite === "rechts" ? 0 : -leiste.spalt.links - raster.anchors.leftMargin
                    anchors.rightMargin: leiste.lage.seite === "rechts" ? -leiste.spalt.rechts : 0
                    anchors.topMargin: leiste.lage.seite === "unten" ? 0 : -leiste.spalt.oben - raster.anchors.topMargin
                    anchors.bottomMargin: leiste.lage.seite === "unten" ? -leiste.spalt.unten : 0
                    hoverEnabled: true
                    onClicked: K.zeige("start")
                }
                Hinweis { wo: start; zeigen: startmaus.containsMouse && K.modus === ""; text: "Start" }
            }

            Suche {
                visible: leiste.l.suche !== "keine" && !leiste.hochkant
                skin: leiste.skin
                Layout.fillHeight: true
            }

            Repeater {
                id: reihe
                model: K.leiste
                delegate: Symbol {
                    skin: leiste.skin
                    hochkant: leiste.hochkant
                    dicke: leiste.dicke
                    spalt: leiste.spalt
                    nummeriert: K.winGehalten
                    onDruecken: K.druecke(index)
                }
            }

            Item {
                id: mitte
                Layout.fillWidth: true
                Layout.fillHeight: true
                readonly property bool passt: !leiste.hochkant && tipp.implicitWidth + (funki.visible ? 2 * funki.width + 12 : 0) <= width
                Image {
                    id: funki
                    visible: leiste.w.figur === true && (leiste.hochkant || mitte.width > width)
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
                    anchors.centerIn: parent
                    skin: leiste.skin
                    passend: leiste.tipps
                    visible: passend.length > 0 && mitte.passt
                    hoehe: Math.min(leiste.dicke - 10, 44)
                }
                // Kein Platz für den ganzen Satz (senkrechte oder volle Leiste): ein Knopf, der die Sammlung öffnet.
                Rectangle {
                    id: knopf
                    visible: leiste.tipps.length > 0 && !mitte.passt && (leiste.hochkant ? mitte.height : mitte.width) >= 34
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: leiste.hochkant ? parent.height - height - 6 : (parent.height - height) / 2
                    width: 32; height: 32
                    radius: tipp.radius > 0 ? 16 : 0
                    color: tipp.color
                    border.width: tipp.border.width
                    border.color: tipp.border.color
                    Accessible.role: Accessible.Button
                    Accessible.name: "Tipp zeigen"
                    Accessible.onPressAction: K.zeige("tricks")
                    Bild { anchors.centerIn: parent; width: 18; height: 18; zeichen: "tipp"; farbe: tipp.t.text }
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
                model: K.ablage
                delegate: AblageFeld {
                    skin: leiste.skin
                    hochkant: leiste.hochkant
                    dicke: leiste.dicke
                    eng: leiste.eng
                    visible: index < leiste.a.anzahl
                    onEinsetzen: K.fuegeEin(index)
                }
            }

            // ------------------------------------------------ Infobereich
            Repeater {
                model: K.info
                delegate: Item {
                    id: eintrag
                    required property var model
                    Layout.preferredWidth: leiste.hochkant ? leiste.dicke : 30 + (zusatz.text ? zusatz.implicitWidth + 4 : 0)
                    Layout.preferredHeight: leiste.hochkant ? 30 : leiste.dicke
                    Accessible.role: Accessible.Button
                    Accessible.name: model.name
                    Rectangle {
                        anchors.centerIn: parent
                        width: parent.width - 2; height: Math.min(parent.height, 38)
                        radius: Thema.ecke
                        color: Qt.alpha(leiste.l.text, infomaus.containsMouse ? .13 : 0)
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
                readonly property var s: K.system
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : lagereihe.implicitWidth + 16
                Layout.preferredHeight: leiste.hochkant ? lagereihe.implicitHeight + 16 : leiste.dicke
                Accessible.role: Accessible.Button
                Accessible.name: "Netz, Ton und Akku"
                Accessible.onPressAction: K.zeige("schnell")
                Rectangle {
                    anchors.centerIn: parent
                    width: parent.width - 2; height: leiste.hochkant ? parent.height : Math.min(parent.height, 38)
                    radius: Thema.ecke
                    color: Qt.alpha(leiste.l.text, lagemaus.containsMouse || K.modus === "schnell" ? .13 : 0)
                }
                Grid {
                    id: lagereihe
                    anchors.centerIn: parent
                    flow: leiste.hochkant ? Grid.TopToBottom : Grid.LeftToRight
                    columns: leiste.hochkant ? 1 : 4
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
                property date jetzt: new Date()
                Layout.preferredWidth: leiste.hochkant ? leiste.dicke : zeit.implicitWidth + 18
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
                        if (n.getMinutes() !== uhr.jetzt.getMinutes() || n.getDate() !== uhr.jetzt.getDate()) {
                            uhr.jetzt = n;
                        }
                    }
                }
                Rectangle {
                    anchors.centerIn: parent
                    width: parent.width - 2; height: leiste.hochkant ? parent.height : Math.min(parent.height, 46)
                    radius: Thema.ecke
                    color: Qt.alpha(leiste.l.text, uhrmaus.containsMouse || K.modus === "zeit" ? .13 : 0)
                }
                Column {
                    id: zeit
                    anchors.centerIn: parent
                    Schrift {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Qt.formatTime(uhr.jetzt, "HH:mm")
                        color: leiste.l.text
                        font.pixelSize: leiste.dicke < 44 ? 13 : 15
                    }
                    Schrift {
                        visible: leiste.dicke >= 38
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Qt.formatDate(uhr.jetzt, leiste.hochkant && leiste.dicke < 76 ? "dd.MM." : "dd.MM.yyyy")
                        color: leiste.l.text
                        font.pixelSize: leiste.dicke < 44 ? 11 : 12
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
                    anchors.rightMargin: -leiste.spalt.rechts - raster.anchors.rightMargin
                    anchors.topMargin: leiste.hochkant ? 0 : -leiste.spalt.oben
                    anchors.bottomMargin: -leiste.spalt.unten - raster.anchors.bottomMargin
                    hoverEnabled: true
                    onClicked: K.zeige("zeit")
                }
                Hinweis { wo: uhr; zeigen: uhrmaus.containsMouse && K.modus === ""; text: uhr.jetzt.toLocaleDateString(Qt.locale("de_DE"), "dddd, d. MMMM yyyy") }
            }
        }
    }
}
