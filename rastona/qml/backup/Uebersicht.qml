import QtQuick
import QtQuick.Layouts
import "../dateien"

// Ist alles gut? Eine Karte je Backup, darunter die wenigen Dinge zum Einstellen
ColumnLayout {
    id: u
    property var fenster
    readonly property var w: D.w
    readonly property var farben: ({ gut: "#2f9e62", teil: "#d97706", alt: "#d97706", fehler: "#d13438", leer: "#8391a1", abgebrochen: "#d97706" })
    readonly property var titel: ({ gut: "Deine Dateien sind gesichert", teil: "Gesichert, aber nicht alles", alt: "Dein Backup ist alt", fehler: "Das Backup hat nicht geklappt", leer: "Von diesem Rechner ist noch nichts gesichert" })
    spacing: 12

    // ---- Noch nichts eingerichtet
    ColumnLayout {
        visible: u.w.ziele.length === 0
        spacing: 12
        RowLayout {
            spacing: 16
            Rectangle { implicitWidth: 72; implicitHeight: 72; radius: 36; color: Qt.alpha(F.akzent, .15); Z { anchors.centerIn: parent; width: 38; height: 38; zeichen: "schild"; strich: 1.3; farbe: F.akzentwort } }
            ColumnLayout {
                spacing: 4
                Absatz { text: "Heb deine Dateien doppelt auf"; font.pixelSize: 20; font.weight: Font.DemiBold; lineHeight: 1 }
                Absatz { text: "Geht der Rechner kaputt oder löschst du etwas aus Versehen, holst du es aus dem Backup zurück." }
            }
        }
        Karte {
            abstand: 13
            Repeater {
                model: ["Du steckst eine USB-Platte an.", "Rastona kopiert deine Dateien verschlüsselt darauf.", "Rastona holt zur Probe ein paar Dateien zurück. Erst wenn sie stimmen, gilt das Backup."]
                Item {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true; implicitHeight: Math.max(26, satz.height + 5)
                    Rectangle { width: 26; height: 26; radius: 13; color: F.akzent; T { anchors.centerIn: parent; text: index + 1; color: F.akzenttext; font.weight: Font.Bold } }
                    Absatz { id: satz; x: 38; y: 5; width: parent.width - x; text: modelData }
                }
            }
        }
        Absatz { visible: !u.w.bereit; color: F.neben; font.pixelSize: 13; text: "Rastona holt dafür einmal das freie Programm „restic“ aus den Quellen deines Systems und fragt nach deinem Passwort." }
        RowLayout {
            spacing: 10
            Knopf { text: u.w.beschaeftigt === "holen" ? "Wird geholt …" : "Backup einrichten"; betont: true; enabled: !u.w.beschaeftigt; onClicked: u.fenster.richteEin("einrichten") }
            Knopf { text: "Ich habe schon ein Backup"; enabled: !u.w.beschaeftigt; onClicked: u.fenster.richteEin("verbinden") }
        }
        T { visible: u.w.beschaeftigt === "holen"; Layout.fillWidth: true; text: u.w.zeile; color: F.neben; font.pixelSize: 13 }
    }

    // ---- Eine Karte je Backup
    Repeater {
        model: u.w.ziele
        Karte {
            id: k
            required property var modelData
            readonly property var b: modelData
            readonly property bool laeuft: !!u.w.lauf && u.w.lauf.ziel === b.id
            readonly property color ton: u.farben[laeuft ? "leer" : b.lage]
            abstand: 12
            RowLayout {
                spacing: 16
                Rectangle {
                    Layout.alignment: Qt.AlignTop
                    implicitWidth: 52; implicitHeight: 52; radius: 26; color: Qt.alpha(k.laeuft ? F.akzent : k.ton, .17)
                    Z { anchors.centerIn: parent; width: 28; height: 28; strich: 2; zeichen: k.laeuft ? "platte" : k.b.lage === "gut" ? "haken" : k.b.lage === "leer" ? "platte" : "info"; farbe: k.laeuft ? F.akzentwort : k.ton }
                }
                Column {        // kein ColumnLayout: Das merkt sich beim ersten Zeichnen zu große Höhen, und die Zeilen überlappen
                    Layout.fillWidth: true
                    Layout.alignment: Qt.AlignTop
                    spacing: 6
                    Absatz { width: parent.width; text: k.laeuft ? (u.w.lauf.was === "holen" ? "Zurückholen läuft" : u.w.lauf.was === "pruefen" ? "Prüfung läuft" : "Backup läuft") : k.b.schaden ? "Dieses Backup ist beschädigt" : u.titel[k.b.lage]; font.pixelSize: 20; font.weight: Font.DemiBold; lineHeight: 1 }
                    Absatz { width: parent.width; visible: !k.b.nie; text: "Zuletzt " + k.b.zuletzt + " auf „" + k.b.name + "“, " + k.b.dateien; color: F.neben; font.pixelSize: 13 }
                    Absatz { width: parent.width; visible: k.b.nie && !k.laeuft; text: "Ziel: „" + k.b.name + "“"; color: F.neben; font.pixelSize: 13 }
                    RowLayout {
                        width: parent.width
                        visible: k.b.probe !== "" && !k.laeuft
                        spacing: 6
                        Z { width: 14; height: 14; strich: 2.4; zeichen: k.b.probe.startsWith("Probe bestanden") ? "haken" : "zu"; farbe: k.b.probe.startsWith("Probe bestanden") ? "#2f9e62" : "#d13438" }
                        T { Layout.fillWidth: true; text: k.b.probe; color: F.neben; font.pixelSize: 13 }
                    }
                }
            }
            ColumnLayout {
                visible: k.laeuft
                spacing: 8
                Balken { anteil: k.laeuft ? u.w.lauf.anteil : -1 }
                Absatz { text: k.laeuft ? u.w.lauf.text + (u.w.lauf.mehr ? " " + u.w.lauf.mehr : "") : ""; color: F.neben; font.pixelSize: 13 }
            }
            Repeater {
                model: k.laeuft ? [] : k.b.hinweise
                Rectangle {
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: ht.implicitHeight + 18; radius: F.klein; color: Qt.alpha(k.ton, .13)
                    Absatz { id: ht; x: 12; y: 9; width: parent.width - 24; text: modelData; font.pixelSize: 13 }
                }
            }
            RowLayout {
                spacing: 10
                Knopf { visible: !k.laeuft; text: "Jetzt sichern"; betont: true; enabled: !u.w.lauf && !u.w.beschaeftigt; onClicked: D.sichere(k.b.id) }
                Knopf { visible: !k.laeuft; text: "Zurückholen"; enabled: !u.w.lauf; onClicked: u.fenster.zeigeHolen(k.b.id) }
                Knopf { visible: !k.laeuft && k.b.art === "laufwerk"; text: "Platte auswerfen"; enabled: !u.w.lauf && !u.w.beschaeftigt; onClicked: D.wirfAus(k.b.id) }
                Knopf { visible: !k.laeuft && k.b.geschrumpft; text: "Das ist Absicht"; enabled: !u.w.lauf; onClicked: D.schrumpfenGewollt(k.b.id) }
                Knopf { visible: k.laeuft; text: "Anhalten"; onClicked: D.halteAn() }
                Absatz { visible: k.laeuft; text: "Du kannst das Fenster schließen. Es geht trotzdem weiter."; color: F.neben; font.pixelSize: 13 }
                Item { Layout.fillWidth: true; visible: !k.laeuft }
                Taster {
                    zeichen: "mehr"; hilfe: "Mehr zu diesem Backup"
                    onClicked: {
                        const p = mapToItem(null, 0, height + 4), z = k.b, zu = !!u.w.lauf;
                        u.fenster.menue.zeige([
                            z.unlesbar.length || z.ohne.length ? { name: "Was fehlt im Backup?", zeichen: "liste", tu: () => u.fenster.zeigeText("Was fehlt im Backup?", z.unlesbar.map(f => f + ": nicht lesbar").concat(z.ohne).join("\n")) } : null,
                            { name: z.offen ? "Mit Passwort schützen" : "Passwort ändern", zeichen: "schloss", aus: zu, tu: () => u.fenster.zeigePasswort(z.id) },
                            z.offen ? null : { name: "Neuer Rettungszettel", zeichen: "blatt", aus: zu || z.mitzettel, tu: () => u.fenster.zeigeZettel(z.id) },
                            { name: "Jedes Teil prüfen", zeichen: "lupe", aus: zu, tu: () => D.pruefeAlles(z.id) },
                            { name: "Alte Stände entfernen …", zeichen: "muell", aus: zu, tu: () => D.zeigeAusduennen(z.id) },
                            { trenner: true },
                            { name: "Nicht mehr benutzen …", zeichen: "zu", aus: zu, tu: () => u.fenster.frage("Dieses Backup nicht mehr benutzen?", "Rastona sichert dann nicht mehr auf „" + z.name + "“. Die gesicherten Dateien bleiben auf der Platte. Zum Öffnen brauchst du später das Passwort oder den Rettungszettel.", "Nicht mehr benutzen", () => D.vergiss(z.id)) }
                        ].filter(e => e), p.x, p.y);
                    }
                }
            }
        }
    }

    // ---- Einstellen
    Karte {
        visible: u.w.ziele.length > 0
        abstand: 15
        Zeilenwahl {
            name: "Von selbst sichern"; hilfe: u.w.wann === "hand" ? "Aus. Rastona erinnert dich, wenn das letzte Backup alt ist." : "Sobald die Platte angesteckt und es wieder Zeit ist"
            Taster { Layout.alignment: Qt.AlignTop; wort: u.w.wanntext; klappt: true; onClicked: { const p = mapToItem(null, 0, height + 4), e = (k, n) => ({ name: n, haken: u.w.wann === k, tu: () => D.stelle("wann", k) }); u.fenster.menue.zeige([e("hand", "Nur wenn ich drücke"), u.w.bastler ? e("stunde", "Jede Stunde") : null, e("tag", "Jeden Tag"), e("woche", "Jede Woche"), e("monat", "Jeden Monat")], p.x, p.y); } }
        }
        Zeilenwahl {
            name: "Was gesichert wird"; hilfe: u.w.was.length ? u.w.was.join(", ") : "Alles, was dir gehört"
            Knopf { text: "Ändern"; onClicked: u.fenster.zeigeAuswahl() }
        }
        Zeilenwahl {
            name: "Zweites Backup"; hilfe: "Eine zweite Platte an einem anderen Ort hilft auch bei Feuer oder Diebstahl."
            Knopf { text: "Dazunehmen"; onClicked: u.fenster.richteEin("einrichten") }
        }
        Taster { Layout.leftMargin: -8; zeichen: "platte"; wort: "Ein vorhandenes Backup verbinden"; onClicked: u.fenster.richteEin("verbinden") }
    }
    Bastler { visible: u.w.ziele.length > 0 && u.w.bastler; Layout.fillWidth: true }
}
