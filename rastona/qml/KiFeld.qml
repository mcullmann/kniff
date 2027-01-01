import QtQuick
import QtQuick.Layouts

// Was darf die KI? Stufen, Start, Not-Aus, Skins und Regeln in Worten, Absturzhilfe (Win+Umschalt+J)
FocusScope {
    id: feld
    readonly property var s: Ki.stand
    readonly property var f: JSON.parse(Ki.frageStand)
    readonly property bool fragt: s.an && f.an          // „KI dazu fragen“: Dann ist hier nur die Frage zu sehen
    readonly property bool uebrig: s.an && !fragt
    readonly property int breite: fragt ? 560 : 480
    readonly property int hoehe: Math.min(spalte.implicitHeight + 36, K.lage.frei.height - 16)
    property bool sicher: false         // fragt vor „Alles“ nach
    readonly property var stufen: [
        { id: "reden", name: "Nur reden", text: "Antwortet dir. Sieht keine Dateien." },
        { id: "ordner", name: "Bestimmte Ordner", text: "Benutzt nur, was in deinen gewählten Ordnern liegt." },
        { id: "programme", name: "Bestimmte Programme", text: "Bedient nur Programme von deiner Liste, auf einem eigenen Bildschirm." },
        { id: "alles", name: "Alles", text: "Darf alles, was du auch darfst. Hier sperrt Rastona nichts ab." }
    ].filter(t => s.erlaubt.includes(t.id))

    Rollfeld {
        id: rolle
        anchors.fill: parent
        anchors.margins: 18
        ColumnLayout {
            id: spalte
            width: rolle.availableWidth
            spacing: 10
            RowLayout {
                Ueberschrift { Layout.fillWidth: true; text: "KI-Helfer" }
                Schrift { text: feld.s.an ? "An" : "Aus"; color: Thema.neben }
                Umschalter {
                    focus: !feld.fragt
                    checked: feld.s.an
                    enabled: feld.s.erlaubt.length > 1
                    Accessible.name: "KI ein und aus"
                    onToggled: checked ? Ki.setzeStufe("reden") : Ki.notaus()
                }
            }
            Schrift {
                visible: !feld.s.an
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: feld.s.erlaubt.length < 2 ? "Auf diesem Rechner ist die KI nicht erlaubt. Ändern kann das nur, wer ihn verwaltet." : "Die KI ist aus. Schaltest du sie ein, darf sie zuerst nur reden. Mehr erlaubst du ihr selbst."
            }

            // ---- Eine Frage zu Dateien oder markiertem Text
            Column {            // kein ColumnLayout: Das ordnete mit Qt 6.4 nicht neu, wenn Knöpfe dazukamen oder wegfielen
                id: fragen
                visible: feld.fragt
                Layout.fillWidth: true
                spacing: 10
                property bool ganz: false
                Timer { id: nachUnten; interval: 60; onTriggered: { const r = runden.itemAt(runden.count - 1), c = rolle.contentItem; if (r) c.contentY = Math.max(0, Math.min(fragen.y + r.y, c.contentHeight - c.height)); } }
                readonly property bool liest: feld.f.art === "liest"
                readonly property bool geht: feld.s.kann_fragen && !feld.s.fehlt && !liest && (feld.f.text !== "" || feld.f.bild === "" || feld.s.sieht) && !(feld.f.art === "bild" && feld.f.bild === "")
                readonly property var vorschlaege: feld.f.zweck === "einfach" ? [["In leichter Sprache", fragen.leicht], ["Was soll ich jetzt tun?", "Was muss ich wegen dieses Textes tun, und bis wann? Antworte in höchstens drei sehr kurzen Sätzen. Wenn nichts zu tun ist, sag das."], ["Schwere Wörter erklären", "Erkläre die schweren Wörter aus dem Text, jedes mit einem kurzen Satz."]]
                    : feld.f.bild && feld.s.sieht ? [["Was ist zu sehen?", "Beschreibe, was auf dem Bild zu sehen ist: zuerst das Wichtigste in einem Satz, dann die Einzelheiten."], ["Lies mir den Text vor", "Gib den Text wieder, der auf dem Bild steht, in der Reihenfolge, in der man ihn liest."],
                        ...(feld.f.quelle === "fenster" || feld.f.quelle === "schirm" ? [["Was kann ich hier tun?", "Das Bild zeigt ein Programm auf meinem Bildschirm. Sag mir in einfachen Worten, was ich hier tun kann und wo ich dafür klicken muss."]] : [])]
                    : [["Erklär es mir", "Erkläre mir den Text einfach."], ["In leichter Sprache", fragen.leicht], ["Kurz zusammenfassen", "Fasse den Text in wenigen Sätzen zusammen."], ["Auf Deutsch übersetzen", "Übersetze den Text ins Deutsche."],
                       ["Fehler suchen", "Suche Fehler im Text und nenne sie mit einer Verbesserung."]]
                // Nach den Regeln für Leichte Sprache, soweit sie ohne Gestaltung gehen
                readonly property string leicht: "Schreibe den Text in leichter Sprache. Kurze Sätze mit höchstens zehn Wörtern. In jedem Satz nur ein Gedanke, jeder Satz in einer eigenen Zeile. Einfache Wörter, keine Fremdwörter und keine Abkürzungen. Ein schweres Wort, das nötig ist, erklärst du gleich. Zahlen, Namen, Geldbeträge und Fristen bleiben genau gleich. Lass nichts Wichtiges weg und erfinde nichts dazu."
                readonly property bool denkt: feld.s.arbeit === "frage"
                function stelle(t, name) { if (t.trim() !== "" && geht && feld.s.arbeit === "") { Ki.stelleFrage(t, name || ""); eigene.text = ""; } }
                Schrift {
                    width: fragen.width; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.weight: Font.DemiBold
                    maximumLineCount: 3; elide: Text.ElideRight
                    text: fragen.liest ? "Einen Augenblick, ich lese den Text …" : (feld.f.art === "auswahl" && feld.f.text ? "Das hast du markiert:" : feld.f.art === "fenster" && feld.f.text ? "Das steht im Fenster:" : feld.f.art === "bild" && feld.f.bild ? "Dieses Bild zeigst du der KI:" : feld.f.namen.length ? feld.f.namen.join(", ") : feld.f.fehler ? "Das geht leider nicht" : "Was möchtest du wissen?")
                }
                Schrift { visible: feld.f.fehler !== ""; width: fragen.width; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: feld.f.fehler }
                Rectangle {
                    visible: feld.f.text !== ""
                    width: fragen.width
                    implicitHeight: Math.min(vorschau.implicitHeight, fragen.ganz ? 320 : 92) + 16
                    radius: Thema.ecke
                    color: Thema.feld
                    Rollfeld {
                        id: vorschaurolle
                        anchors { fill: parent; margins: 8 }
                        Schrift { id: vorschau; width: vorschaurolle.availableWidth; wrapMode: Text.Wrap; font.pixelSize: 12; textFormat: Text.PlainText; text: fragen.ganz ? feld.f.text : feld.f.text.slice(0, 600) + (feld.f.text.length > 600 ? " …" : "") }
                    }
                }
                Rectangle {
                    visible: feld.f.bild !== ""
                    width: fragen.width
                    implicitHeight: 236
                    radius: Thema.ecke
                    color: Thema.feld
                    Image {
                        anchors { fill: parent; margins: 8 }
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                        cache: false
                        sourceSize.width: 1080
                        source: feld.f.bild ? "file://" + feld.f.bild : ""
                        Accessible.role: Accessible.Graphic
                        Accessible.name: "Das Bild, das die KI bekommt"
                    }
                }
                Flow {
                    visible: feld.f.quellen.length > 1 && !feld.f.verlauf.length && !fragen.denkt
                    width: fragen.width
                    spacing: 8
                    Repeater {
                        model: feld.f.quellen
                        Knopf { required property string modelData; text: ({ fenster: "Nur das Fenster", schirm: "Ganzer Bildschirm", kopiert: "Das kopierte Bild" })[modelData]; enabled: modelData !== feld.f.quelle; onClicked: Ki.nimmBild(modelData) }
                    }
                }
                Schrift {
                    visible: feld.f.bild !== "" && !feld.s.sieht
                    width: fragen.width; wrapMode: Text.WordWrap
                    text: !feld.s.bilder ? "Du hast der KI verboten, Bilder anzusehen. Ändern kannst du das unter „Mehr einstellen“." : feld.s.helfer + " kann hier keine Bilder ansehen. Wähl unter „Mehr einstellen“ einen anderen Helfer, zum Beispiel Claude Code oder Codex."
                }
                Schrift {
                    visible: feld.f.text !== "" || feld.f.bild !== "" && feld.s.sieht
                    width: fragen.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Thema.neben
                    text: (feld.f.bild !== "" && feld.s.sieht ? fragen.denkt || feld.f.verlauf.length ? "Dieses Bild ging" : "Wenn du fragst, geht dieses Bild" : fragen.denkt || feld.f.verlauf.length ? "Dieser Text ging" : "Wenn du fragst, geht dieser Text") + " an den Anbieter von " + feld.s.helfer + "." + (feld.f.gekuerzt ? " Er ist gekürzt: Nur der Anfang geht mit." : "")
                }
                Flow {
                    visible: feld.f.text !== "" && !feld.f.verlauf.length && !fragen.denkt
                    width: fragen.width
                    spacing: 8
                    Knopf { visible: feld.f.text.length > 600 || vorschau.implicitHeight > 92; text: fragen.ganz ? "Weniger zeigen" : "Ganz zeigen"; onClicked: fragen.ganz = !fragen.ganz }
                    Knopf { text: "Text weglassen"; onClicked: Ki.ohneText() }
                }
                Repeater {
                    id: runden
                    model: feld.f.verlauf
                    // Bei langen Antworten rollt die Klappe zur neuesten Frage
                    onItemAdded: (i, runde) => { if (i === feld.f.verlauf.length - 1) nachUnten.restart(); }
                    Column {
                        id: runde
                        required property var modelData
                        required property int index
                        width: fragen.width
                        spacing: 6
                        Rectangle { width: runde.width; implicitHeight: 1; color: Qt.alpha(Thema.text, .18) }
                        Schrift { width: runde.width; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.weight: Font.DemiBold; text: runde.modelData.frage }
                        TextEdit {
                            width: runde.width
                            readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText
                            color: Thema.text; selectionColor: Thema.akzent; selectedTextColor: Thema.akzenttext
                            font.family: Thema.schriftart; font.pixelSize: 15
                            text: runde.modelData.antwort
                        }
                        Flow {
                            width: runde.width
                            spacing: 8
                            Knopf { visible: feld.s.stimme; text: "Vorlesen"; bild: "lautsprecher"; onClicked: Ki.liesVor(runde.index) }
                            Knopf { text: kopiert.running ? "Kopiert" : "Antwort kopieren"; bild: "ablage"; onClicked: { Ki.kopiereAntwort(runde.index); kopiert.restart(); } Timer { id: kopiert; interval: 2000 } }
                        }
                    }
                }
                Schrift { visible: feld.f.verlauf.length > 0; width: fragen.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Thema.neben; text: "Die KI kann sich irren. Prüfe Wichtiges nach." }
                Schrift { visible: !feld.s.kann_fragen; width: fragen.width; wrapMode: Text.WordWrap; text: "Dein eigener Helfer kann hier keine Fragen beantworten. Wähl unter „Mehr einstellen“ einen anderen." }
                Flow {
                    visible: (feld.f.text !== "" || feld.f.bild !== "") && !feld.f.verlauf.length && fragen.geht && !fragen.denkt
                    width: fragen.width
                    spacing: 8
                    Repeater {
                        model: fragen.vorschlaege
                        Knopf { required property var modelData; required property int index; betont: index === 0 && feld.f.zweck !== ""; text: modelData[0]; enabled: feld.s.arbeit === ""; onClicked: fragen.stelle(modelData[1], modelData[0]) }
                    }
                }
                RowLayout {
                    visible: fragen.geht && !fragen.denkt
                    width: fragen.width
                    spacing: 8
                    Eingabe {
                        id: eigene
                        focus: feld.fragt
                        Layout.fillWidth: true
                        maximumLength: 2000
                        placeholderText: feld.f.verlauf.length ? "Frag weiter" : "Oder frag etwas Eigenes"
                        Accessible.name: "Deine Frage"
                        onVisibleChanged: if (visible) forceActiveFocus()
                        Component.onCompleted: if (feld.fragt) forceActiveFocus()
                        onAccepted: fragen.stelle(text)
                    }
                    Knopf { text: "Fragen"; betont: true; enabled: eigene.text.trim() !== "" && feld.s.arbeit === ""; onClicked: fragen.stelle(eigene.text) }
                }
                RowLayout {
                    visible: fragen.denkt
                    spacing: 8
                    Schrift { Layout.fillWidth: true; text: feld.s.helfer + " denkt nach …" }
                    Knopf { text: "Abbrechen"; onClicked: Ki.brich_ab() }
                }
            }

            // ---- Absturz
            ColumnLayout {
                visible: feld.uebrig && feld.s.absturz.text !== undefined
                Layout.fillWidth: true
                spacing: 8
                Schrift { Layout.fillWidth: true; wrapMode: Text.WordWrap; font.weight: Font.DemiBold; text: feld.s.absturz.kurz || "" }
                Schrift { visible: feld.s.antwort === ""; Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Thema.neben; text: "Nur das hier geht an " + feld.s.helfer + ":" }
                Rectangle {
                    visible: feld.s.antwort === ""
                    Layout.fillWidth: true
                    implicitHeight: auszug.implicitHeight + 16
                    radius: Thema.ecke
                    color: Thema.feld
                    Schrift { id: auszug; anchors { fill: parent; margins: 8 } wrapMode: Text.WrapAnywhere; font.pixelSize: 12; textFormat: Text.PlainText; text: feld.s.absturz.text || "" }
                }
                Schrift { visible: feld.s.antwort !== ""; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText; text: feld.s.antwort }
                RowLayout {
                    spacing: 8
                    Knopf { visible: feld.s.antwort === ""; betont: true; enabled: feld.s.arbeit === ""; text: feld.s.arbeit === "absturz" ? "Denkt nach …" : "Erklären lassen"; onClicked: Ki.erklaere() }
                    Knopf { text: feld.s.antwort === "" ? "Nein danke" : "Fertig"; onClicked: { Ki.brich_ab(); Ki.absturzWeg(); } }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: Qt.alpha(Thema.text, .18) }
            }

            // ---- Stufen
            Repeater {
                model: feld.uebrig ? feld.stufen : []
                ColumnLayout {
                    id: stufe
                    required property var modelData
                    readonly property bool gewaehlt: feld.s.stufe === modelData.id
                    Layout.fillWidth: true
                    spacing: 6
                    Zeile {
                        Layout.fillWidth: true
                        text: stufe.modelData.name + ". " + stufe.modelData.text
                        highlighted: stufe.gewaehlt
                        onClicked: {
                            feld.sicher = stufe.modelData.id === "alles" && !stufe.gewaehlt;
                            if (!feld.sicher) Ki.setzeStufe(stufe.modelData.id);
                        }
                        Keys.onReturnPressed: clicked()
                        contentItem: RowLayout {
                            spacing: 10
                            Rectangle {
                                implicitWidth: 18; implicitHeight: 18; radius: 9
                                color: "transparent"
                                border.width: 2
                                border.color: stufe.gewaehlt ? Thema.akzent : Thema.neben
                                Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: Thema.akzent; visible: stufe.gewaehlt }
                            }
                            ColumnLayout {
                                spacing: 1
                                Schrift { text: stufe.modelData.name; font.weight: Font.DemiBold }
                                Schrift { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: stufe.modelData.text; font.pixelSize: 13; color: Thema.neben }
                            }
                        }
                    }
                    RowLayout {
                        visible: stufe.modelData.id === "alles" && feld.sicher
                        Layout.leftMargin: 38
                        spacing: 8
                        Schrift { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: "Sie kann dann auch Dateien löschen und in deinem Namen schreiben. Wirklich?" }
                        Knopf { text: "Ja, alles"; onClicked: { feld.sicher = false; Ki.setzeStufe("alles"); } }
                        Knopf { text: "Nein"; betont: true; onClicked: feld.sicher = false }
                    }
                    KiProgramme {
                        visible: stufe.gewaehlt && stufe.modelData.id === "programme"
                        Layout.fillWidth: true
                        Layout.leftMargin: 38
                    }
                    KiOrdner {
                        visible: stufe.gewaehlt && (stufe.modelData.id === "ordner" || stufe.modelData.id === "programme")
                        Layout.fillWidth: true
                        Layout.leftMargin: 38
                        klappe: true
                        noetig: stufe.modelData.id === "ordner"
                    }
                    Schrift {
                        visible: stufe.gewaehlt && stufe.modelData.id === "programme"
                        Layout.fillWidth: true
                        Layout.leftMargin: 38
                        wrapMode: Text.WordWrap
                        font.pixelSize: 13
                        color: Thema.neben
                        text: "Die Programme starten dort frisch: ohne deine Anmeldungen, Lesezeichen und anderen Dateien."
                    }
                }
            }
            Schrift {
                visible: feld.uebrig
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                font.pixelSize: 13
                color: Thema.neben
                text: "Was die KI lesen darf, geht an ihren Anbieter." + (feld.s.grenzen ? " " + feld.s.grenzen : "")
            }
            Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText; text: feld.s.meldung || (feld.s.an ? feld.s.fehlt : "") }
            Flow {
                visible: feld.s.an
                Layout.fillWidth: true
                spacing: 8
                Knopf { visible: feld.fragt; text: "Fertig"; onClicked: { Ki.frageFertig(); K.klappe_zu(); } }
                Knopf { visible: feld.uebrig && !feld.s.fehlt; betont: true; text: feld.s.helfer + " starten"; bild: "ki"; onClicked: Ki.starte() }
                Knopf { visible: feld.s.fehlt !== "" && feld.s.seite !== ""; betont: true; text: feld.s.helfer + " einrichten"; bild: "runterladen"; onClicked: Ki.richteEin(feld.s.kennung) }
                Knopf { visible: feld.s.laeuft.length > 0; text: "Not-Aus"; bild: "aus"; onClicked: Ki.notaus() }
                Knopf { visible: feld.uebrig && !feld.s.fehlt && feld.s.kann_fragen; text: "Etwas fragen"; onClicked: Ki.frageAuswahl() }
                Knopf { visible: feld.uebrig && !feld.s.fehlt && feld.s.kann_fragen; text: "In leichter Sprache"; onClicked: K.tue("ki-einfach") }
                Knopf { visible: feld.uebrig && !feld.s.fehlt && feld.s.sieht; text: "Bild beschreiben"; onClicked: K.tue("ki-bild") }
                Knopf { visible: feld.uebrig; text: "Protokoll"; onClicked: Ki.protokoll() }
                Knopf { text: "Mehr einstellen"; onClicked: K.tue("einstellungen-ki") }
            }

            // ---- In Worten
            ColumnLayout {
                visible: feld.uebrig && !feld.s.fehlt && feld.s.kann_fragen
                Layout.fillWidth: true
                spacing: 8
                Rectangle { Layout.fillWidth: true; height: 1; color: Qt.alpha(Thema.text, .18) }
                Schrift { text: "Sag, wie es aussehen soll"; font.weight: Font.DemiBold }
                Eingabe {
                    id: wunsch
                    Layout.fillWidth: true
                    maximumLength: 1000
                    placeholderText: "Ein Skin wie ein Sonnenuntergang am Meer"
                    Accessible.name: "Dein Wunsch"
                    onAccepted: if (feld.s.arbeit === "") Ki.skin(text)
                }
                RowLayout {
                    visible: feld.s.arbeit !== "skin" && feld.s.arbeit !== "regel"
                    spacing: 8
                    Knopf { text: "Skin machen"; bild: "pinsel"; enabled: wunsch.text.trim() !== "" && feld.s.arbeit === ""; onClicked: Ki.skin(wunsch.text) }
                    Knopf { text: "Fensterregel machen"; enabled: wunsch.text.trim() !== "" && feld.s.arbeit === ""; onClicked: Ki.regel(wunsch.text) }
                }
                RowLayout {
                    visible: feld.s.arbeit === "skin" || feld.s.arbeit === "regel"
                    spacing: 8
                    Schrift { Layout.fillWidth: true; text: feld.s.helfer + " denkt nach …" }
                    Knopf { text: "Abbrechen"; onClicked: Ki.brich_ab() }
                }
                Schrift { visible: feld.s.neu !== ""; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText; text: feld.s.neu }
                RowLayout {
                    visible: feld.s.neu !== ""
                    spacing: 8
                    Knopf { text: "Behalten"; betont: true; onClicked: Ki.nimm_an() }
                    Knopf { text: "Zurücknehmen"; onClicked: Ki.nimm_zurueck() }
                }
            }
        }
    }
}
