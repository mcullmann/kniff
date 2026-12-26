import QtQuick
import QtQuick.Layouts

// Was darf die KI? Stufen, Start, Not-Aus, Skins und Regeln in Worten, Absturzhilfe (Win+Umschalt+J)
FocusScope {
    id: feld
    readonly property var s: Ki.stand
    readonly property int breite: 480
    readonly property int hoehe: Math.min(spalte.implicitHeight + 36, K.lage.frei.height - 16)
    property bool sicher: false         // fragt vor „Alles“ nach
    property bool waehlt: false         // Liste der Programme ist offen
    readonly property var stufen: [
        { id: "reden", name: "Nur reden", text: "Antwortet dir. Sieht keine Dateien." },
        { id: "ordner", name: "Ein Ordner", text: "Liest und ändert nur, was in deinem gewählten Ordner liegt." },
        { id: "programme", name: "Bestimmte Programme", text: "Bedient nur Programme von deiner Liste, auf einem eigenen Bildschirm." },
        { id: "alles", name: "Alles", text: "Darf alles, was du auch darfst. Hier sperrt Kniff nichts ab." }
    ]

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
                    focus: true
                    checked: feld.s.an
                    Accessible.name: "KI ein und aus"
                    onToggled: checked ? Ki.setzeStufe("reden") : Ki.notaus()
                }
            }
            Schrift {
                visible: !feld.s.an
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: "Die KI ist aus. Schaltest du sie ein, darf sie zuerst nur reden. Mehr erlaubst du ihr selbst."
            }

            // ---- Absturz
            ColumnLayout {
                visible: feld.s.an && feld.s.absturz.text !== undefined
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
                model: feld.s.an ? feld.stufen : []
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
                            feld.waehlt = false;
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
                    RowLayout {
                        visible: stufe.gewaehlt && (stufe.modelData.id === "ordner" || stufe.modelData.id === "programme")
                        Layout.leftMargin: 38
                        spacing: 8
                        Bild { Layout.preferredWidth: 18; Layout.preferredHeight: 18; zeichen: "ordner" }
                        Schrift {
                            Layout.fillWidth: true
                            elide: Text.ElideMiddle
                            textFormat: Text.PlainText
                            text: feld.s.ordner || (stufe.modelData.id === "ordner" ? "Noch kein Ordner gewählt" : "Kein Ordner freigegeben")
                        }
                        Knopf { text: feld.s.ordner ? "Ändern" : "Ordner wählen"; betont: !feld.s.ordner && stufe.modelData.id === "ordner"; onClicked: Ki.waehleOrdner() }
                    }
                    Flow {
                        visible: stufe.gewaehlt && stufe.modelData.id === "programme"
                        Layout.fillWidth: true
                        Layout.leftMargin: 38
                        spacing: 6
                        Repeater {
                            model: feld.s.programme
                            Knopf {
                                required property var modelData
                                text: modelData.name + "  ×"
                                Accessible.name: modelData.name + " nicht mehr erlauben"
                                onClicked: Ki.programm(modelData.id, false)
                            }
                        }
                        Knopf { text: feld.waehlt ? "Fertig" : "Programm erlauben"; bild: feld.waehlt ? "" : "plus"; betont: feld.s.programme.length === 0; onClicked: feld.waehlt = !feld.waehlt }
                    }
                    ListView {
                        visible: stufe.gewaehlt && stufe.modelData.id === "programme" && feld.waehlt
                        Layout.fillWidth: true
                        Layout.leftMargin: 38
                        Layout.preferredHeight: 190
                        clip: true
                        model: visible ? K.alleProgramme : []
                        delegate: Zeile {
                            required property var modelData
                            readonly property bool drin: feld.s.programme.some(p => p.id === modelData.id)
                            width: ListView.view.width
                            text: (drin ? "✓  " : "") + modelData.name
                            highlighted: drin
                            onClicked: Ki.programm(modelData.id, !drin)
                        }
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
                visible: feld.s.an
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                font.pixelSize: 13
                color: Thema.neben
                text: "Was die KI lesen darf, geht an ihren Anbieter."
            }
            Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText; text: feld.s.meldung || (feld.s.an ? feld.s.fehlt || feld.s.ordnerfehler : "") }
            Flow {
                visible: feld.s.an
                Layout.fillWidth: true
                spacing: 8
                Knopf { visible: !feld.s.fehlt; betont: true; text: feld.s.helfer + " starten"; bild: "ki"; onClicked: Ki.starte() }
                Knopf { visible: feld.s.fehlt !== "" && feld.s.seite !== ""; betont: true; text: "So installierst du " + feld.s.helfer; onClicked: Ki.oeffneSeite(feld.s.seite) }
                Knopf { visible: feld.s.laeuft.length > 0; text: "Not-Aus"; bild: "aus"; onClicked: Ki.notaus() }
                Knopf { text: "Protokoll"; onClicked: Ki.protokoll() }
                Knopf { text: "Anderer Helfer"; onClicked: K.tue("einstellungen-ki") }
            }

            // ---- In Worten
            ColumnLayout {
                visible: feld.s.an && !feld.s.fehlt && feld.s.kann_fragen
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
