import QtQuick
import QtQuick.Layouts
import ".."

// Bildschirme mit der Maus oder den Pfeiltasten anordnen, darunter alles zum gewählten.
Column {
    id: seite
    property bool alles: false          // „Erweitert“; verstellte Werte sind auch ohne das zu sehen, sonst fände niemand zurück
    readonly property var liste: Schirme.liste
    property string wahl: ""
    readonly property var s: liste.find(x => x.name === wahl) || liste.find(x => x.haupt) || liste[0] || null
    readonly property bool mehrere: liste.length > 1
    readonly property bool gesperrt: Schirme.frist > 0
    readonly property real spiel: 9 / tisch.mass      // so nah rasten gleiche Kanten ein
    spacing: 20

    Karte {
        width: parent.width
        rand: 14
        Item {
            id: tisch
            width: parent.width
            height: seite.mehrere ? 330 : 200
            readonly property var an: seite.liste.filter(x => x.an && !x.gleich)
            readonly property real l: Math.min(...an.map(x => x.x))
            readonly property real o: Math.min(...an.map(x => x.y))
            readonly property real b: Math.max(...an.map(x => x.x + x.breite)) - l
            readonly property real h: Math.max(...an.map(x => x.y + x.hoehe)) - o
            readonly property real mass: an.length ? Math.min((width - 60) / b, (height - (seite.mehrere ? 90 : 40)) / h, .19) : .1
            readonly property real dx: (width - b * mass) / 2 - l * mass
            readonly property real dy: (height - h * mass) / 2 - o * mass
            property var ziel: ({})
            Rectangle {        // hier landet der Bildschirm beim Loslassen
                visible: tisch.ziel.breite > 0
                x: tisch.dx + (tisch.ziel.x || 0) * tisch.mass; y: tisch.dy + (tisch.ziel.y || 0) * tisch.mass; z: 3
                width: (tisch.ziel.breite || 0) * tisch.mass - 4; height: (tisch.ziel.hoehe || 0) * tisch.mass - 4
                radius: Thema.kaertchen
                color: "transparent"
                border { width: 2; color: Thema.text }
            }
            Rectangle {
                visible: tisch.ziel.breite > 0
                z: 4
                anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 4 }
                width: hinweis.width + 24; height: 28; radius: 14
                color: Thema.text
                Schrift { id: hinweis; anchors.centerIn: parent; text: tisch.ziel.text || ""; color: Thema.grund; font.pixelSize: 13 }
            }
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
                    radius: Thema.kaertchen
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
                        if (w && seite.mehrere && e.modifiers & Qt.ShiftModifier) {
                            seite.wahl = modelData.name;
                            const p = modelData.platz;
                            if (p) Schirme.stelle(modelData.name, p.bezug, p.seite, p.versatz + 10 * (p.hoch ? w[1] : w[0]));
                            e.accepted = true;
                        } else if (w && seite.mehrere) {
                            seite.wahl = modelData.name;
const n = modelData.platz;
                            if (n) Schirme.stelle(modelData.name, n.bezug, w[0] < 0 ? "links" : w[0] > 0 ? "rechts" : w[1] < 0 ? "oben" : "unten", 0);
                            e.accepted = true;
                        }
                    }
                    Column {
                        anchors.centerIn: parent
                        Schrift { anchors.horizontalCenter: parent.horizontalCenter; text: [schirm.modelData.nr].concat(schirm.modelData.haupt ? schirm.gleiche.map(x => x.nr) : []).join(" + "); font.pixelSize: 30; font.weight: Font.Bold; color: schirm.gewaehlt ? Thema.akzenttext : Thema.text }
                        Schrift { anchors.horizontalCenter: parent.horizontalCenter; width: schirm.width - 12; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; font.pixelSize: 13; text: schirm.modelData.titel; color: schirm.gewaehlt ? Thema.akzenttext : Thema.neben }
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
                        function ort() { return [Math.round((schirm.x - tisch.dx) / tisch.mass), Math.round((schirm.y - tisch.dy) / tisch.mass), Math.round(seite.spiel)]; }
                        onPositionChanged: if (drag.active) tisch.ziel = Schirme.vorschau(schirm.modelData.name, ...ort())
                        onCanceled: tisch.ziel = {}
                        onReleased: {
                            tisch.ziel = {};
                            if (drag.active) Schirme.lege(schirm.modelData.name, ...ort());
                        }
                    }
                }
            }
        }
        Schrift { visible: seite.mehrere; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: "Zieh die Bildschirme so hin, wie sie vor dir stehen, auch höher oder tiefer."; color: Thema.neben; font.pixelSize: 13; bottomPadding: 10 }
        Flow {
            width: parent.width
            spacing: 8
            Repeater {
                model: seite.mehrere ? [{ art: "weiter", name: "Erweitern" }, { art: "gleich", name: "Alle zeigen dasselbe" }, { art: "innen", name: "Nur " + ((seite.liste.find(x => x.innen) || seite.liste[0]).nr) }, { art: "aussen", name: seite.liste.length > 2 ? "Nur die anderen" : "Nur " + ((seite.liste.find(x => x !== (seite.liste.find(y => y.innen) || seite.liste[0]))).nr) }] : []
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

    // Genau einstellen, was die Maus nur ungefähr trifft.
    Karte {
        id: platz
        readonly property var p: seite.s && seite.s.an && !seite.s.gleich ? seite.s.platz : null
        readonly property var andere: tisch.an.filter(x => seite.s && x.name !== seite.s.name)
        visible: !!p && seite.alles
        enabled: !seite.gesperrt
        width: parent.width
        titel: seite.s ? "Platz von " + seite.s.nr : ""
        function stelle(versatz) { Schirme.stelle(seite.s.name, p.bezug, p.seite, versatz); }
        Stellzeile {
            width: parent.width
            z_: ({ name: "Wo steht er?", art: "wahl", bild: "monitor", werte: [].concat(...platz.andere.map(a => [["links", "Links von "], ["rechts", "Rechts von "], ["oben", "Über "], ["unten", "Unter "]].map(o => [o[0] + " " + a.name, o[1] + a.nr]))) })
            wert: platz.p ? platz.p.seite + " " + platz.p.bezug : ""
            onGeaendert: neu => Schirme.stelle(seite.s.name, neu.slice(neu.indexOf(" ") + 1), neu.split(" ")[0], 0)
        }
        Stellzeile {
            width: parent.width; strich: true
            z_: {
                const p = platz.p;
                if (!p) return { name: "", art: "info" };
                const wie = p.hoch ? ["tiefer", "höher"] : ["weiter rechts", "weiter links"];
                return { name: p.hoch ? "Höhenunterschied" : "Seitlich versetzt", art: "zahl", von: -9999, bis: 9999, schritt: 10,
                         hilfe: p.versatz === 0 ? "Beide fangen " + (p.hoch ? "oben" : "links") + " gleich an." : Math.abs(p.versatz) + " Punkte " + wie[p.versatz < 0 ? 1 : 0] + " als " + p.nr + (p.cm ? ", etwa " + String(p.cm).replace(".", ",") + " cm." : ".") };
            }
            wert: platz.p ? platz.p.versatz : 0
            onGeaendert: neu => platz.stelle(neu)
        }
        Item {
            visible: !!platz.p && platz.p.frei !== 0
            width: parent.width
            height: kanten.height + 14
            Flow {
                id: kanten
                anchors { left: parent.left; right: parent.right; leftMargin: 16; rightMargin: 16 }
                spacing: 8
                Repeater {
                    model: platz.p ? [[platz.p.hoch ? "Oben gleich" : "Links gleich", 0], ["Mitte auf Mitte", Math.round(platz.p.frei / 2)], [platz.p.hoch ? "Unten gleich" : "Rechts gleich", platz.p.frei]] : []
                    Knopf { required property var modelData; text: modelData[0]; betont: platz.p.versatz === modelData[1]; onClicked: platz.stelle(modelData[1]) }
                }
            }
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
            visible: seite.mehrere
            z_: ({ name: "Was zeigt er?", art: "wahl", bild: "monitor",
                   werte: [["eigen", "Ein eigenes Bild (erweitert)"]].concat(eines.s.haupt ? [] : [["gleich", "Dasselbe wie " + (seite.liste.find(x => x.haupt) || { nr: 1 }).nr]], [["aus", "Nichts (ausgeschaltet)"]]) })
            wert: eines.s.zeigt
            onGeaendert: neu => eines.setze("zeigt", neu)
        }
        Stellzeile {
            width: parent.width; strich: true
            visible: seite.mehrere && eines.s.an
            z_: ({ name: "Hauptbildschirm", hilfe: "Hier sind Leiste und Startmenü.", art: "schalter", aktiv: !eines.s.haupt })
            wert: eines.s.haupt === true
            onGeaendert: neu => eines.setze("haupt", true)
        }
        Stellzeile {
            width: parent.width; strich: seite.mehrere
            visible: eines.s.an && (seite.alles || eines.s.modus !== eines.s.wunschmodus)
            z_: ({ name: "Auflösung", art: "wahl", werte: eines.s.aufloesungen.map(a => [a.kennung, a.text]) })
            wert: eines.s.modus
            onGeaendert: neu => eines.setze("modus", neu)
        }
        Stellzeile {
            width: parent.width; strich: true
            visible: eines.s.an && seite.alles
            z_: ({ name: "Bilder pro Sekunde", hilfe: "Mehr ist flüssiger, kostet aber Akku.", art: eines.s.raten.length > 1 ? "wahl" : "info", werte: eines.s.raten.map(a => [a.kennung, a.text]) })
            wert: eines.s.raten.length > 1 ? eines.s.rate : eines.s.raten.length ? eines.s.raten[0].text : ""
            onGeaendert: neu => eines.setze("rate", neu)
        }
        Stellzeile {
            width: parent.width; strich: seite.mehrere || seite.alles
            visible: eines.s.an && !eines.s.gleich
            z_: ({ name: "Größe der Anzeige", hilfe: "Macht alles größer oder kleiner. Neben 100 % wird das Bild etwas weicher; nur größere Schrift bleibt scharf.", art: "wahl",
                   werte: [...new Set([50, 75, 90, 100, 110, 125, 150, 175, 200, 225, 250, 300, 350, 400, 500, eines.s.groesse])].sort((a, b) => a - b).map(g => [g, g + " %" + (g === eines.s.empfohlen ? "  (empfohlen)" : "")]) })
            wert: eines.s.groesse
            onGeaendert: neu => eines.setze("groesse", neu)
        }
        Stellzeile {
            width: parent.width; strich: true
            visible: eines.s.an && eines.s.kann_drehen === true && (seite.alles || eines.s.drehung !== "normal")
            z_: ({ name: "Drehen", art: "wahl", werte: [["normal", "Quer"], ["right", "Hochkant, nach rechts gedreht"], ["left", "Hochkant, nach links gedreht"], ["inverted", "Auf dem Kopf"]] })
            wert: eines.s.drehung
            onGeaendert: neu => eines.setze("drehung", neu)
        }
        Stellzeile {
            width: parent.width; strich: true
            visible: eines.s.an && eines.s.kann_spiegeln === true && (seite.alles || eines.s.spiegel !== "normal")
            z_: ({ name: "Spiegeln", hilfe: "Für Beamer hinter der Leinwand.", art: "wahl", werte: [["normal", "Nein"], ["x", "Links und rechts vertauscht"], ["y", "Oben und unten vertauscht"], ["xy", "Beides"]] })
            wert: eines.s.spiegel
            onGeaendert: neu => eines.setze("spiegel", neu)
        }
    }

    Knopf { visible: eines.s.an; text: "Nur die Schrift größer machen"; bild: "text"; onClicked: K.tue("einstellungen-schrift") }

    Karte {
        id: licht
        readonly property bool regelbar: eines.s.innen === true && K.system.hell >= 0
        visible: eines.s.an && (seite.alles || regelbar || !!eines.s.profil || Object.keys(eines.s.farben).some(k => eines.s.farben[k] !== 100))
        width: parent.width
        titel: seite.alles ? "Helligkeit und Farben" : "Helligkeit"
        Stellzeile {
            width: parent.width
            visible: licht.regelbar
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
                width: parent.width; strich: index > 0 || licht.regelbar
                visible: seite.alles || wert !== 100
                z_: ({ name: modelData.name, hilfe: modelData.hilfe, art: "regler", von: modelData.von, bis: modelData.bis, schritt: 5, einheit: "%" })
                wert: eines.s.farben[modelData.id] || 100
                ruecksetzbar: wert !== 100
                onGeaendert: neu => Schirme.setzeFarbe(eines.s.name, modelData.id, neu)
                onZurueck: Schirme.setzeFarbe(eines.s.name, modelData.id, 100)
            }
        }
        Stellzeile {
            width: parent.width; strich: true
            visible: seite.alles || wert !== ""
            z_: ({ name: "Farbprofil", hilfe: "Eine ICC-Datei vom Hersteller oder aus einer Messung. Damit stimmen Farben genau.", art: "wahl", werte: [["", "Keines"]].concat(Schirme.profile, [["?", "Datei wählen …"]]) })
            wert: eines.s.profil || ""
            onGeaendert: neu => { Schirme.setzeProfil(eines.s.name, neu); if (neu === "?") gezeigt = Qt.binding(() => wert); }
        }
    }

    // Anordnungen mit Namen: ein Klick statt jedes Mal neu zu ziehen.
    Karte {
        visible: seite.alles || Schirme.anordnungen.length > 0
        width: parent.width
        titel: "Gespeicherte Anordnungen"
        Repeater {
            model: Schirme.anordnungen
            Stellzeile {
                required property var modelData
                required property int index
                width: parent.width; strich: index > 0
                enabled: !seite.gesperrt
                z_: ({ name: modelData.name, hilfe: modelData.passt ? modelData.text : "Dafür sind gerade andere Bildschirme angesteckt.", art: "info", bild: "monitor",
                       knoepfe: (modelData.passt ? [{ id: "nimm", name: "Verwenden", bild: "haken" }] : []).concat([{ id: "weg", name: "Vergessen", bild: "muell", frage: "Diese Anordnung vergessen?" }]) })
                wert: ""
                onKnopf: k => k === "nimm" ? Schirme.nimmAnordnung(modelData.name) : Schirme.vergissAnordnung(modelData.name)
            }
        }
        Item {
            width: parent.width
            height: neue.height + 24
            RowLayout {
                id: neue
                anchors { left: parent.left; right: parent.right; margins: 16; verticalCenter: parent.verticalCenter }
                spacing: 8
                Eingabe { id: name; Layout.fillWidth: true; maximumLength: 40; placeholderText: "Name, zum Beispiel Büro"; Accessible.name: "Name der Anordnung"; onAccepted: merke.click() }
                Knopf { id: merke; text: "Jetzige merken"; bild: "plus"; enabled: name.text.trim() !== "" && !Schirme.anders && !seite.gesperrt; onClicked: { Schirme.merkeAnordnung(name.text); name.text = ""; } }
            }
        }
    }

    Column {
        visible: seite.alles
        width: parent.width
        spacing: 8
        Karte {
            width: parent.width
            titel: "Technik"
            Stellzeile {
                width: parent.width
                visible: eines.s.an && !eines.s.gleich
                enabled: !seite.gesperrt
                z_: ({ name: "Größe genau", hilfe: "Jeder Wert von 50 bis 500 %.", art: "zahl", von: 50, bis: 500, schritt: 5, einheit: "%" })
                wert: eines.s.groesse || 100
                onGeaendert: neu => eines.setze("groesse", neu)
            }
            Repeater {
                model: eines.s.angaben || []
                Stellzeile {
                    required property var modelData
                    width: parent.width; strich: true
                    z_: ({ name: modelData[0], art: "info" })
                    wert: modelData[1]
                }
            }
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
