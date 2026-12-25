import QtQuick
import QtQuick.Layouts
import ".."

// Bildschirme mit der Maus oder den Pfeiltasten anordnen, darunter alles zum gewählten.
Column {
    id: seite
    readonly property var liste: Schirme.liste
    property string wahl: ""
    readonly property var s: liste.find(x => x.name === wahl) || liste.find(x => x.haupt) || liste[0] || null
    readonly property bool mehrere: liste.length > 1
    readonly property bool gesperrt: Schirme.frist > 0
    spacing: 20

    Karte {
        width: parent.width
        rand: 14
        Item {
            id: tisch
            width: parent.width
            height: seite.mehrere ? 250 : 200
            readonly property var an: seite.liste.filter(x => x.an && !x.gleich)
            readonly property real l: Math.min(...an.map(x => x.x))
            readonly property real o: Math.min(...an.map(x => x.y))
            readonly property real b: Math.max(...an.map(x => x.x + x.breite)) - l
            readonly property real h: Math.max(...an.map(x => x.y + x.hoehe)) - o
            readonly property real mass: an.length ? Math.min((width - 60) / b, (height - 40) / h, .16) : .1
            readonly property real dx: (width - b * mass) / 2 - l * mass
            readonly property real dy: (height - h * mass) / 2 - o * mass
            Repeater {
                model: tisch.an
                Rectangle {
                    id: schirm
                    required property var modelData
                    readonly property bool gewaehlt: seite.s && seite.s.name === modelData.name
                    readonly property var gleiche: seite.liste.filter(x => x.an && x.gleich)
                    x: tisch.dx + modelData.x * tisch.mass
                    y: tisch.dy + modelData.y * tisch.mass
                    width: modelData.breite * tisch.mass - 4
                    height: modelData.hoehe * tisch.mass - 4
                    radius: 7
                    z: ziehen.pressed ? 2 : gewaehlt ? 1 : 0
                    color: gewaehlt ? Thema.akzent : Qt.tint(Thema.grund, Qt.alpha(Thema.text, .2))
                    border.width: activeFocus ? 3 : 1
                    border.color: activeFocus ? Thema.text : Qt.alpha(Thema.text, .35)
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: "Bildschirm " + modelData.nr + ", " + modelData.titel
                    onActiveFocusChanged: if (activeFocus) seite.wahl = modelData.name
                    Keys.onPressed: e => {
                        const w = { [Qt.Key_Left]: [-1, 0], [Qt.Key_Right]: [1, 0], [Qt.Key_Up]: [0, -1], [Qt.Key_Down]: [0, 1] }[e.key];
                        if (w && seite.mehrere) {
                            seite.wahl = modelData.name;
                            Schirme.lege(modelData.name, modelData.x + w[0] * modelData.breite * 1.6, modelData.y + w[1] * modelData.hoehe * 1.6);
                            e.accepted = true;
                        }
                    }
                    Column {
                        anchors.centerIn: parent
                        Schrift { anchors.horizontalCenter: parent.horizontalCenter; text: [schirm.modelData.nr].concat(schirm.modelData.haupt ? schirm.gleiche.map(x => x.nr) : []).join(" + "); font.pixelSize: 32; font.weight: Font.Bold; color: schirm.gewaehlt ? Thema.akzenttext : Thema.text }
                        Schrift { anchors.horizontalCenter: parent.horizontalCenter; width: schirm.width - 12; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; font.pixelSize: 12; text: schirm.modelData.titel; color: schirm.gewaehlt ? Thema.akzenttext : Thema.neben }
                    }
                    Bild { visible: schirm.modelData.haupt && seite.mehrere; x: 7; y: 7; width: 14; height: 14; zeichen: "sternvoll"; farbe: schirm.gewaehlt ? Thema.akzenttext : Thema.text }
                    MouseArea {
                        id: ziehen
                        anchors.fill: parent
                        enabled: !seite.gesperrt
                        cursorShape: seite.mehrere ? Qt.SizeAllCursor : Qt.ArrowCursor
                        preventStealing: true      // sonst hält die Seite schnelles Ziehen für Blättern
                        drag.target: seite.mehrere ? schirm : null
                        onPressed: { seite.wahl = schirm.modelData.name; schirm.forceActiveFocus(); }
                        onReleased: if (drag.active) Schirme.lege(schirm.modelData.name, Math.round((schirm.x - tisch.dx) / tisch.mass), Math.round((schirm.y - tisch.dy) / tisch.mass))
                    }
                }
            }
        }
        Schrift { visible: seite.mehrere; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "Zieh die Bildschirme so hin, wie sie vor dir stehen."; color: Thema.neben; font.pixelSize: 12; bottomPadding: 10 }
        Flow {
            width: parent.width
            spacing: 8
            Repeater {
                model: seite.mehrere ? [{ art: "weiter", name: "Erweitern" }, { art: "gleich", name: "Alle zeigen dasselbe" }, { art: "innen", name: "Nur der erste" }, { art: "aussen", name: "Nur die anderen" }] : []
                Knopf { required property var modelData; enabled: !seite.gesperrt; text: modelData.name; onClicked: Schirme.ordne(modelData.art) }
            }
            // Abgeschaltete Bildschirme sind im Bild nicht zu sehen, aber hier zu wählen.
            Repeater {
                model: seite.liste.filter(x => !x.an || x.gleich)
                Knopf { required property var modelData; bild: "monitor"; text: modelData.nr + "  " + modelData.titel + (modelData.an ? "" : " (aus)"); betont: seite.wahl === modelData.name; onClicked: seite.wahl = modelData.name }
            }
            Knopf { visible: seite.mehrere; text: "Nummern zeigen"; bild: "tipp"; onClicked: Schirme.zeigeNummern() }
            Knopf { text: "Bildschirm suchen"; bild: "neustart"; enabled: !seite.gesperrt; onClicked: Schirme.suche() }
        }
    }

    Karte {
        id: eines
        visible: seite.s !== null
        enabled: !seite.gesperrt
        width: parent.width
        titel: seite.s ? (seite.mehrere ? seite.s.nr + "  " : "") + seite.s.titel : ""
        readonly property var s: seite.s || { an: false, aufloesungen: [], raten: [], eigen: [], farben: {}, name: "" }
        function setze(feld, wert) { Schirme.aendere(s.name, feld, wert); }
        Stellzeile {
            width: parent.width
            z_: ({ name: "Anschluss " + eines.s.name, hilfe: eines.s.zoll ? String(eines.s.zoll).replace(".", ",") + " Zoll" : "", art: seite.mehrere ? "schalter" : "info", bild: "monitor" })
            wert: seite.mehrere ? eines.s.an : "an"
            onGeaendert: neu => eines.setze("an", neu)
        }
        Stellzeile {
            width: parent.width; strich: true
            visible: seite.mehrere && eines.s.an
            z_: ({ name: "Hauptbildschirm", hilfe: "Hier sind Leiste und Startmenü.", art: "schalter", aktiv: !eines.s.haupt })
            wert: eines.s.haupt === true
            onGeaendert: neu => eines.setze("haupt", true)
        }
        Stellzeile {
            width: parent.width; strich: true
            visible: eines.s.an
            z_: ({ name: "Auflösung", art: "wahl", werte: eines.s.aufloesungen.map(a => [a.kennung, a.text]) })
            wert: eines.s.modus
            onGeaendert: neu => eines.setze("modus", neu)
        }
        Stellzeile {
            width: parent.width; strich: true
            visible: eines.s.an
            z_: ({ name: "Bilder pro Sekunde", hilfe: "Mehr ist flüssiger, kostet aber Akku.", art: eines.s.raten.length > 1 ? "wahl" : "info", werte: eines.s.raten.map(a => [a.kennung, a.text]) })
            wert: eines.s.raten.length > 1 ? eines.s.rate : eines.s.raten.length ? eines.s.raten[0].text : ""
            onGeaendert: neu => eines.setze("rate", neu)
        }
        Stellzeile {
            width: parent.width; strich: true
            visible: eines.s.an && !eines.s.gleich
            z_: ({ name: "Größe der Anzeige", hilfe: "Macht alles größer oder kleiner. Neben 100 % wird das Bild etwas weicher.", art: "wahl",
                   werte: [75, 90, 100, 110, 125, 150, 175, 200, 250].concat([75, 90, 100, 110, 125, 150, 175, 200, 250].includes(eines.s.groesse) ? [] : [eines.s.groesse]).sort((a, b) => a - b).map(g => [g, g + " %"]) })
            wert: eines.s.groesse
            onGeaendert: neu => eines.setze("groesse", neu)
        }
        Stellzeile {
            width: parent.width; strich: true
            visible: eines.s.an && eines.s.kann_drehen === true
            z_: ({ name: "Drehen", art: "wahl", werte: [["normal", "Quer"], ["right", "Hochkant, nach rechts gedreht"], ["left", "Hochkant, nach links gedreht"], ["inverted", "Auf dem Kopf"]] })
            wert: eines.s.drehung
            onGeaendert: neu => eines.setze("drehung", neu)
        }
        Stellzeile {
            width: parent.width; strich: true
            visible: eines.s.an && eines.s.kann_spiegeln === true
            z_: ({ name: "Spiegeln", hilfe: "Für Beamer hinter der Leinwand.", art: "wahl", werte: [["normal", "Nein"], ["x", "Links und rechts vertauscht"], ["y", "Oben und unten vertauscht"], ["xy", "Beides"]] })
            wert: eines.s.spiegel
            onGeaendert: neu => eines.setze("spiegel", neu)
        }
    }

    Karte {
        visible: eines.s.an
        width: parent.width
        titel: "Helligkeit und Farben"
        Stellzeile {
            width: parent.width
            visible: eines.s.innen === true && K.system.hell >= 0
            z_: ({ name: "Helligkeit", art: "regler", von: 5, bis: 100, schritt: 1, einheit: "%", bild: "sonne" })
            wert: K.system.hell
            onGeaendert: neu => K.setzeHell(neu)
        }
        Repeater {
            model: [{ id: "hell", name: "Bild abdunkeln", hilfe: "Dunkelt das Bild selbst ab, auch wenn der Bildschirm keine Regelung anbietet.", von: 20, bis: 100 },
                    { id: "kontrast", name: "Kontrast", hilfe: "", von: 50, bis: 150 }, { id: "gamma", name: "Dunkle Stellen aufhellen", hilfe: "Auch Gamma genannt.", von: 40, bis: 250 }]
            Stellzeile {
                required property var modelData
                required property int index
                width: parent.width; strich: index > 0 || K.system.hell >= 0
                z_: ({ name: modelData.name, hilfe: modelData.hilfe, art: "regler", von: modelData.von, bis: modelData.bis, schritt: 5, einheit: "%" })
                wert: eines.s.farben[modelData.id] || 100
                ruecksetzbar: wert !== 100
                onGeaendert: neu => Schirme.setzeFarbe(eines.s.name, modelData.id, neu)
                onZurueck: Schirme.setzeFarbe(eines.s.name, modelData.id, 100)
            }
        }
    }

    Column {
        id: bastler
        property bool offen: false
        width: parent.width
        spacing: 8
        Knopf { text: "Für Bastler"; bild: bastler.offen ? "hoch" : "runter"; onClicked: bastler.offen = !bastler.offen }
        Karte {
            visible: bastler.offen
            width: parent.width
            Repeater {
                model: eines.s.eigen
                Stellzeile {
                    required property var modelData
                    width: parent.width
                    z_: ({ name: modelData.titel, hilfe: modelData.name, art: "wahl", werte: modelData.werte.map(w => [w, w]) })
                    wert: modelData.wert
                    onGeaendert: neu => Schirme.setzeEigen(eines.s.name, modelData.name, neu)
                }
            }
            Item {
                width: parent.width
                height: eigene.implicitHeight + 24
                Flow {
                    id: eigene
                    anchors { left: parent.left; right: parent.right; margins: 16; verticalCenter: parent.verticalCenter }
                    spacing: 8
                    Schrift { text: "Eigene Auflösung"; height: 36; verticalAlignment: Text.AlignVCenter; rightPadding: 10 }
                    Eingabe { id: eb; width: 90; placeholderText: "1600"; validator: IntValidator { bottom: 1; top: 9999 } }
                    Schrift { text: "×"; height: 36; verticalAlignment: Text.AlignVCenter }
                    Eingabe { id: eh; width: 90; placeholderText: "900"; validator: IntValidator { bottom: 1; top: 9999 } }
                    Schrift { text: "bei"; height: 36; verticalAlignment: Text.AlignVCenter }
                    Eingabe { id: er; width: 70; placeholderText: "60"; validator: IntValidator { bottom: 1; top: 999 } }
                    Schrift { text: "Hz"; height: 36; verticalAlignment: Text.AlignVCenter }
                    Knopf { text: "Hinzufügen"; enabled: eb.text !== "" && eh.text !== ""; onClicked: Schirme.eigeneAufloesung(eines.s.name, Number(eb.text), Number(eh.text), Number(er.text || 60)) }
                }
            }
        }
    }
}
