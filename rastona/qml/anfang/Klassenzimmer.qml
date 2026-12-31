import QtQuick
import QtQuick.Layouts
import ".."

// Bereich für Lehrkräfte: einschalten, freigeben, sehen, wie weit alle sind.
Rollfeld {
    id: feld
    property var daten: ({ kapitel: [], kurse: [] })
    signal urkunde(string kurs, string kennung)
    property string teil: "schueler"        // schueler, kapitel, einrichten
    property string auf: ""                 // aufgeklappter Schüler
    property string weg: ""                 // soll entfernt werden, noch nicht bestätigt
    readonly property var liste: Schule.frei ? JSON.parse(Schule.liste) : []
    readonly property var offen: JSON.parse(Schule.offen)
    function frei(id) { return offen === null || offen.includes(id); }
    function beginne() { zahl.text = ""; auf = ""; weg = ""; teil = "schueler"; Schule.oeffne(""); }
    function waehle() { if (zahl.visible) zahl.forceActiveFocus(); else if (los.visible) los.forceActiveFocus(); }

    Column {
        width: feld.width - 12
        spacing: 16
        Satz { width: parent.width; px: 27; font.weight: Font.Bold; text: "Für Lehrkräfte" }
        Satz { visible: Schule.fehler !== ""; width: parent.width; px: 17; font.weight: Font.Bold; color: "#d8452b"; text: Schule.fehler }

        // ---- noch aus
        Column {
            visible: !Schule.an
            width: parent.width
            spacing: 14
            Satz { width: parent.width; px: 18; text: "Schalte das Klassenzimmer ein, wenn mehrere Schüler denselben Rechner benutzen oder du sehen willst, wie weit alle sind." }
            Taster { id: los; betont: true; bild: "haken"; text: "Klassenzimmer einschalten"; onClicked: { feld.teil = "einrichten"; Schule.einschalten(); } }
            Regeln {
                width: parent.width; height: contentHeight
                zeilen: [{ bild: "person", titel: "Jeder hat seinen eigenen Stand", text: "Beim Öffnen sucht jeder sein Tier und seinen Vornamen. Sterne und Fortschritt gehören nur ihm." },
                         { bild: "schloss", titel: "Du gibst frei, was dran ist", text: "Wähl aus, welche Kapitel die Klasse sieht. Alles andere bleibt zu." },
                         { bild: "liste", titel: "Du siehst den Stand der Klasse", text: "Eine Übersicht zeigt je Schüler die Kapitel und Sterne. Du kannst sie als Tabelle speichern und Urkunden drucken." },
                         { bild: "schild", titel: "Nichts geht ins Internet", text: "Gespeichert werden Vorname, Tier, Lernstand und der Tag der letzten Übung, und zwar nur in einem Ordner bei euch." }]
            }
        }

        // ---- Geheimzahl
        Column {
            visible: Schule.an && !Schule.frei
            width: parent.width
            spacing: 12
            Satz { width: parent.width; px: 18; text: Schule.beschaeftigt ? "Einen Moment …" : "Gib die Geheimzahl für Lehrkräfte ein." }
            Row {
                spacing: 12
                Eingabe { id: zahl; width: 220; height: 50; font.pixelSize: 22; echoMode: TextInput.Password; Accessible.name: "Geheimzahl für Lehrkräfte"; onAccepted: { Schule.oeffne(text); text = ""; } }
                Taster { betont: true; text: "Öffnen"; onClicked: { Schule.oeffne(zahl.text); zahl.text = ""; } }
            }
        }

        // ---- offen
        Flow {
            visible: Schule.an && Schule.frei
            width: parent.width
            spacing: 8
            Repeater {
                model: [["schueler", "person", "Schüler"], ["kapitel", "schlossauf", "Kapitel freigeben"], ["einrichten", "zahnrad", "Einrichten"]]
                Taster { required property var modelData; bild: modelData[1]; text: modelData[2]; px: 17; padding: 10; betont: feld.teil === modelData[0]; Accessible.name: modelData[2] + (betont ? ", ausgewählt" : ""); onClicked: feld.teil = modelData[0] }
            }
        }

        Column {
            visible: Schule.an && Schule.frei && feld.teil === "schueler"
            width: parent.width
            spacing: 8
            Satz { visible: feld.liste.length === 0; width: parent.width; px: 18; color: Thema.neben; text: "Noch ist niemand dabei. Jeder Schüler legt sich beim ersten Mal selbst an: „Erste Schritte“ öffnen, dann „Ich bin neu“." }
            Repeater {
                model: feld.liste
                Flaeche {
                    id: zeile
                    required property var modelData
                    readonly property bool offen: feld.auf === modelData.id
                    width: parent.width
                    height: innen.height + 20
                    Column {
                        id: innen
                        x: 14; y: 10
                        width: parent.width - 28
                        spacing: 10
                        RowLayout {
                            width: parent.width
                            spacing: 14
                            Tierbild { Layout.preferredWidth: 46; Layout.preferredHeight: 46; tier: zeile.modelData.tier }
                            Column {
                                Layout.preferredWidth: 190
                                Satz { width: parent.width; px: 18; font.weight: Font.Bold; elide: Text.ElideRight; wrapMode: Text.NoWrap; text: zeile.modelData.name }
                                Satz { width: parent.width; px: 14; color: Thema.neben; text: zeile.modelData.zuletzt ? "zuletzt " + new Date(zeile.modelData.zuletzt + "T12:00").toLocaleDateString(Qt.locale(), Locale.ShortFormat) : "" }
                            }
                            Repeater {
                                model: feld.daten.kurse
                                Column {
                                    id: kt
                                    required property var modelData
                                    readonly property var s: zeile.modelData.bilanz.kurse[modelData.id]
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1        // alle Kurse gleich breit
                                    spacing: 5
                                    Satz { width: parent.width; px: 14; color: Thema.neben; elide: Text.ElideRight; wrapMode: Text.NoWrap; text: kt.modelData.name + ": " + kt.s.fertig + " von " + kt.s.kapitel }
                                    Balken { width: parent.width; teil: kt.s.fertig / Math.max(1, kt.s.kapitel) }
                                }
                            }
                            Bild { Layout.preferredWidth: 20; Layout.preferredHeight: 20; zeichen: "sternvoll"; farbe: "#f2b134" }
                            Satz { Layout.preferredWidth: 34; px: 18; font.weight: Font.Bold; text: zeile.modelData.bilanz.sterne }
                            Taster { bild: zeile.offen ? "hoch" : "runter"; padding: 9; leftPadding: 11; rightPadding: 11; text: ""; Accessible.name: "Einzelheiten zu " + zeile.modelData.name; onClicked: { feld.weg = ""; feld.auf = zeile.offen ? "" : zeile.modelData.id; } }
                        }
                        Grid {
                            id: einzeln
                            visible: zeile.offen
                            width: parent.width
                            columns: Math.max(1, Math.floor(width / 290))
                            columnSpacing: 18; rowSpacing: 4
                            Repeater {
                                model: zeile.offen ? feld.daten.kapitel : []
                                RowLayout {
                                    required property var modelData
                                    width: (einzeln.width - (einzeln.columns - 1) * 18) / einzeln.columns
                                    Satz { Layout.fillWidth: true; px: 15; elide: Text.ElideRight; wrapMode: Text.NoWrap; text: modelData.name }
                                    Sterne { zahl: zeile.modelData.bilanz.je[modelData.id]; px: 16 }
                                }
                            }
                        }
                        Flow {
                            visible: zeile.offen
                            width: parent.width
                            spacing: 10
                            Repeater {
                                model: feld.daten.kurse.filter(k => zeile.modelData.bilanz.urkunden.includes(k.id))
                                Taster { required property var modelData; bild: "fahne"; px: 15; padding: 8; text: modelData.urkunde; onClicked: feld.urkunde(modelData.id, zeile.modelData.id) }
                            }
                            Taster { visible: feld.weg !== zeile.modelData.id; bild: "muell"; px: 15; padding: 8; text: "Entfernen"; onClicked: feld.weg = zeile.modelData.id }
                            Satz { visible: feld.weg === zeile.modelData.id; px: 15; font.weight: Font.Bold; height: 40; verticalAlignment: Text.AlignVCenter; text: "Lernstand von " + zeile.modelData.name + " für immer löschen?" }
                            Taster { visible: feld.weg === zeile.modelData.id; px: 15; padding: 8; text: "Behalten"; onClicked: feld.weg = "" }
                            Taster { visible: feld.weg === zeile.modelData.id; bild: "muell"; px: 15; padding: 8; text: "Für immer löschen"; onClicked: { feld.weg = ""; feld.auf = ""; Schule.loesche(zeile.modelData.id); } }
                        }
                    }
                }
            }
            Row {
                spacing: 10
                topPadding: 6
                Taster { visible: feld.liste.length > 0; bild: "blatt"; px: 16; padding: 10; text: "Als Tabelle speichern"; onClicked: Schule.alsTabelle() }
                Taster { bild: "neustart"; px: 16; padding: 10; text: "Neu laden"; onClicked: Schule.lade() }
            }
        }

        Column {
            visible: Schule.an && Schule.frei && feld.teil === "kapitel"
            width: parent.width
            spacing: 14
            Satz { width: parent.width; px: 17; color: Thema.neben; text: "Was aus ist, sehen die Schüler mit einem Schloss. Angefangenes bleibt gespeichert." }
            Row {
                spacing: 10
                Taster { bild: "schlossauf"; px: 16; padding: 10; text: "Alle freigeben"; onClicked: Schule.gibAlleFrei(true) }
                Taster { bild: "schloss"; px: 16; padding: 10; text: "Alle sperren"; onClicked: Schule.gibAlleFrei(false) }
            }
            Repeater {
                model: feld.daten.kurse
                Column {
                    id: block
                    required property var modelData
                    width: parent.width
                    spacing: 4
                    Satz { px: 19; font.weight: Font.Bold; text: "Kurs " + block.modelData.name }
                    Grid {
                        id: wahl
                        width: parent.width
                        columns: Math.max(1, Math.floor(width / 320))
                        Repeater {
                            model: feld.daten.kapitel.filter(k => k.kurs === block.modelData.id)
                            Umschalter {
                                id: u
                                required property var modelData
                                required property int index
                                width: wahl.width / wahl.columns
                                text: (index + 1) + ". " + modelData.name
                                contentItem: Satz { text: u.text; px: 16; leftPadding: 54; verticalAlignment: Text.AlignVCenter }
                                checked: feld.frei(modelData.id)
                                onToggled: { Schule.gibFrei(modelData.id, checked); checked = Qt.binding(() => feld.frei(modelData.id)); }
                            }
                        }
                    }
                }
            }
        }

        Column {
            visible: Schule.an && Schule.frei && feld.teil === "einrichten"
            width: parent.width
            spacing: 16
            Flaeche {
                width: parent.width; height: a.height + 30
                Column {
                    id: a
                    x: 18; y: 15; width: parent.width - 36; spacing: 8
                    Satz { width: parent.width; px: 19; font.weight: Font.Bold; text: "Geheimzahl" }
                    Satz { width: parent.width; px: 16; text: Schule.gesichert ? "Dieser Bereich ist mit einer Geheimzahl geschützt." : "Noch kann jeder diesen Bereich öffnen. Leg eine Geheimzahl fest." }
                    Row {
                        spacing: 10
                        Eingabe { id: neueZahl; width: 220; height: 46; font.pixelSize: 19; echoMode: TextInput.Password; placeholderText: "Neue Geheimzahl"; Accessible.name: placeholderText; onAccepted: merken.clicked() }
                        Taster { id: merken; px: 16; padding: 10; enabled: neueZahl.text.length >= 4; opacity: enabled ? 1 : .5; text: "Festlegen"; onClicked: if (enabled) { Schule.setzeZahl(neueZahl.text); neueZahl.text = ""; } }
                        Taster { visible: Schule.gesichert; px: 16; padding: 10; text: "Ausschalten"; onClicked: Schule.setzeZahl("") }
                    }
                    Satz { width: parent.width; px: 14; color: Thema.neben; text: "Mindestens vier Zeichen. Sie hält Neugierige ab, ist aber kein starker Schutz: Wer sich auskennt, kommt an die Dateien im Klassenordner." }
                }
            }
            Flaeche {
                width: parent.width; height: c.height + 30
                Column {
                    id: c
                    x: 18; y: 15; width: parent.width - 36; spacing: 8
                    Satz { width: parent.width; px: 19; font.weight: Font.Bold; text: "Klassenordner" }
                    Satz { width: parent.width; px: 16; wrapMode: Text.WrapAnywhere; text: Schule.ort }
                    Satz { width: parent.width; px: 15; color: Thema.neben; text: Schule.fest ? "Den Ordner hat eure Verwaltung für alle Rechner festgelegt." : "Wähl auf allen Rechnern denselben Ordner auf einem Netzlaufwerk. Dann kann sich jeder an jeden Rechner setzen und findet seinen Stand." }
                    Taster { visible: !Schule.fest; bild: "ordner"; px: 16; padding: 10; text: "Anderen Ordner wählen"; onClicked: Schule.waehleOrdner() }
                }
            }
            Umschalter {
                id: spiel
                text: "Sterne, Abzeichen und Stufen zeigen"
                contentItem: Satz { text: spiel.text; px: 17; leftPadding: 54; verticalAlignment: Text.AlignVCenter }
                checked: Schule.spiel
                onToggled: Schule.setzeSpiel(checked)
            }
            Taster { visible: !Schule.fest; px: 16; padding: 10; text: "Klassenzimmer ausschalten"; onClicked: Schule.ausschalten() }
            Satz { visible: !Schule.fest; width: parent.width; px: 14; color: Thema.neben; text: "Beim Ausschalten geht nichts verloren. Schaltest du es mit demselben Ordner wieder ein, ist alles noch da." }
        }
        Item { width: 1; height: 6 }
    }
}
