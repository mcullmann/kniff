import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

// Was Claude wissen will und was fertig ist. Es kommt von Claude Code auf diesem Rechner (claudemelder.py), aus den Benachrichtigungen von claude.ai
// und, wer das will, aus Vikunja.
ColumnLayout {
    id: feld
    required property var karte
    readonly property bool verbunden: Widgets.allgemein.claude !== ""
    readonly property var melder: Widgets.claude.melder
    readonly property bool bereit: verbunden || melder.an
    readonly property var alle: Widgets.claude.liste
    readonly property var fragen: karte.o.zeigen === "fertig" ? [] : alle.filter(m => m.art === "frage")
    readonly property var fertige: karte.o.zeigen === "fragen" ? [] : alle.filter(m => m.art === "fertig")
    readonly property string titel: fragen.length ? "Claude wartet auf dich (" + fragen.length + ")" : "Neues von Claude"
    readonly property bool eigeneFehler: true
    property int mehr: 0
    readonly property int anzahl: (karte.viel ? 40 : karte.o.anzahl) + mehr
    property string offen: ""           // die Meldung, die gerade ganz zu lesen ist
    property string meldung: ""
    property bool wartet: false
    readonly property string seite: {
        const a = adresse.text.trim().replace(/\/+$/, "");
        return a === "" ? "" : (/^https?:\/\//.test(a) ? "" : "https://") + a + "/user/settings/api-tokens?title=Rastona&scopes=projects:read_all";
    }
    readonly property var nutzung: Widgets.claude.nutzung
    // Ist die Grenze inzwischen zurückgesetzt, stimmt die alte Zahl nicht mehr. Gleich kommt eine neue.
    readonly property var grenzen: karte.o.nutzung && nutzung.abo ? nutzung.liste.filter(n => n.neu === 0 || n.neu * 1000 > karte.zeit.jetzt.getTime()) : []
    function grenzname(n) { return n.art === "sitzung" ? "Aktuelle Sitzung" : n.art === "woche" ? "Diese Woche" : n.art === "modell" ? "Diese Woche, nur " + n.name : n.name; }
    function verbinde() { wartet = true; meldung = ""; Widgets.verbindeClaude(adresse.text, geheim.text); }
    spacing: 4
    Connections {
        target: Widgets
        function onVerbunden(wofuer, fehler) {
            if (wofuer !== "claude" || !feld.wartet) return;
            feld.wartet = false;
            feld.meldung = fehler;
            if (fehler === "") { geheim.text = ""; feld.karte.einstellen = false; }
        }
    }

    Schrift { visible: !feld.bereit && !feld.alle.length && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Hier steht, wenn Claude fertig ist oder etwas von dir wissen will." }
    Knopf { visible: !feld.bereit && !feld.karte.einstellen; betont: true; text: feld.melder.da ? "Einschalten" : "So geht es"; onClicked: { if (feld.melder.da) Widgets.schalteMelder(true); else feld.karte.einstellen = true; } }
    Schrift { visible: text !== "" && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; text: feld.melder.fehler }
    Schrift {
        visible: feld.bereit && !feld.karte.einstellen && !feld.fragen.length && !feld.fertige.length && Widgets.claude.fehler === ""
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Thema.neben
        text: feld.verbunden && !Widgets.claude.geholt ? "Schaue nach …" : "Nichts Neues. Sobald Claude fertig ist oder dich etwas fragt, steht es hier."
    }
    Repeater {
        model: feld.karte.einstellen ? [] : feld.fragen.concat(feld.fertige.slice(0, feld.anzahl))
        ColumnLayout {
            id: eintrag
            required property var modelData
            readonly property bool frage: modelData.art === "frage"
            readonly property bool auf: feld.offen === modelData.id
            readonly property string name: modelData.projekt !== "" ? modelData.projekt : "Claude"
            readonly property string worum: modelData.erlaubnis ? "Claude bittet um Erlaubnis: " + (modelData.text !== "" ? modelData.text : modelData.dazu)
                                            : modelData.text !== "" ? modelData.text : frage ? "Claude wartet auf deine Antwort." : "Claude ist fertig."
            Layout.fillWidth: true
            spacing: 4
            Zeile {
                Layout.fillWidth: true
                Layout.leftMargin: -6
                Layout.rightMargin: -6
                padding: 6
                leftPadding: 6
                text: eintrag.name
                Accessible.name: (eintrag.frage ? "Frage" : "Fertig") + ", " + eintrag.name + ": " + eintrag.worum
                onClicked: feld.offen = eintrag.auf ? "" : eintrag.modelData.id
                contentItem: RowLayout {
                    spacing: 8
                    Rectangle {
                        Layout.alignment: Qt.AlignTop
                        Layout.topMargin: 1
                        implicitWidth: 22; implicitHeight: 22; radius: 11
                        color: eintrag.frage ? "#b45309" : "#1f7a4d"
                        Schrift { visible: eintrag.frage; anchors.centerIn: parent; text: "?"; color: "white"; font.weight: Font.Bold; font.pixelSize: 14 }
                        Bild { visible: !eintrag.frage; anchors.centerIn: parent; width: 14; height: 14; zeichen: "haken"; strich: 2.6; farbe: "white" }
                    }
                    ColumnLayout {
                        spacing: 0
                        RowLayout {
                            spacing: 6
                            Schrift { Layout.fillWidth: true; text: eintrag.name; textFormat: Text.PlainText; font.weight: Font.DemiBold; font.pixelSize: 13; elide: Text.ElideRight }
                            Schrift { text: Worte.vor(eintrag.modelData.zeit, feld.karte.zeit.jetzt); font.pixelSize: 13; color: Thema.neben }
                        }
                        Schrift { Layout.fillWidth: true; text: eintrag.worum; textFormat: Text.PlainText; wrapMode: Text.Wrap; maximumLineCount: eintrag.auf ? 100 : 2; elide: Text.ElideRight; font.pixelSize: 13 }
                        Schrift { visible: eintrag.auf && text !== ""; Layout.fillWidth: true; Layout.topMargin: 6; text: eintrag.modelData.dazu; textFormat: Text.PlainText; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben }
                    }
                }
            }
            Flow {
                visible: eintrag.auf
                Layout.fillWidth: true
                Layout.leftMargin: 31
                Layout.bottomMargin: 4
                spacing: 6
                Knopf { visible: eintrag.modelData.fenster > 0; betont: true; text: "Zum Fenster"; padding: 6; onClicked: Widgets.zeigeClaude(eintrag.modelData.id) }
                Knopf {
                    visible: eintrag.modelData.link !== ""
                    text: eintrag.modelData.quelle === "vikunja" ? "In Vikunja öffnen" : "claude.ai öffnen"
                    padding: 6
                    onClicked: Widgets.oeffne("", eintrag.modelData.link)
                }
                Knopf { text: "Ausblenden"; padding: 6; onClicked: Widgets.claudeGelesen(eintrag.modelData.id) }
            }
        }
    }
    Knopf { visible: !feld.karte.einstellen && feld.fertige.length > feld.anzahl; text: "Mehr zeigen"; padding: 6; onClicked: feld.mehr += 10 }
    Schrift { visible: text !== "" && feld.verbunden && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: Widgets.claude.fehler }

    // ---- Wie viel vom Abo schon verbraucht ist
    Rectangle { visible: nutzungsfeld.visible; Layout.fillWidth: true; Layout.topMargin: 4; implicitHeight: 1; color: Qt.alpha(Thema.text, .14) }
    ColumnLayout {
        id: nutzungsfeld
        visible: !feld.karte.einstellen && feld.grenzen.length > 0
        Layout.topMargin: 2
        spacing: 8
        Repeater {
            model: nutzungsfeld.visible ? feld.grenzen : []
            ColumnLayout {
                id: grenze
                required property var modelData
                readonly property string ab: modelData.neu > 0 ? "Neu ab " + Worte.ab(modelData.neu, feld.karte.zeit.jetzt) : ""
                spacing: 4
                Accessible.role: Accessible.ProgressBar
                Accessible.name: feld.grenzname(modelData) + ": " + modelData.anteil + " % verbraucht. " + ab
                RowLayout {
                    spacing: 6
                    Schrift { Layout.fillWidth: true; text: feld.grenzname(grenze.modelData); font.pixelSize: 13; elide: Text.ElideRight }
                    Schrift { text: grenze.modelData.anteil + " % verbraucht"; font.pixelSize: 13; font.weight: Font.DemiBold }
                }
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 6; radius: 3; color: Qt.alpha(Thema.text, .14)
                    Rectangle { height: 6; radius: 3; width: parent.width * Math.min(1, grenze.modelData.anteil / 100); color: grenze.modelData.anteil >= 90 ? "#dc2626" : grenze.modelData.anteil >= 75 ? "#d97706" : Thema.akzent }
                }
                Schrift { visible: text !== ""; text: grenze.ab; font.pixelSize: 13; color: Thema.neben }
            }
        }
        Schrift { visible: feld.karte.zeit.jetzt.getTime() / 1000 - feld.nutzung.zeit > 1500; text: "Stand: " + Worte.vor(feld.nutzung.zeit, feld.karte.zeit.jetzt); font.pixelSize: 13; color: Thema.neben }
    }

    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 6
        Schrift { text: "Claude Code auf diesem Rechner"; font.weight: Font.DemiBold; font.pixelSize: 13 }
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: 13
            color: Thema.neben
            text: feld.melder.an ? "Eingeschaltet. Es gilt für jedes Claude, das du ab jetzt startest."
                : feld.melder.da ? "Claude sagt dann Bescheid, wenn es fertig ist oder etwas fragt. Rastona trägt das in die Einstellungen von Claude Code ein und hebt vorher eine Kopie auf."
                : "Claude Code ist auf diesem Rechner nicht eingerichtet. Das ist nicht schlimm, unten steht ein anderer Weg."
        }
        Knopf { visible: feld.melder.da || feld.melder.an; betont: !feld.melder.an; padding: 6; text: feld.melder.an ? "Ausschalten" : "Einschalten"; onClicked: Widgets.schalteMelder(!feld.melder.an) }
        Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; text: feld.melder.fehler }
        Schrift { Layout.topMargin: 6; text: "Nutzung deines Abos"; font.weight: Font.DemiBold; font.pixelSize: 13 }
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: 13
            color: Thema.neben
            text: feld.nutzung.fehler !== "" ? feld.nutzung.fehler
                : feld.nutzung.alt ? "Dein Claude Code ist zu alt, um die Nutzung zu nennen. Nach einem Update davon geht es."
                : feld.nutzung.abo && feld.nutzung.liste.length ? "Claude Code nennt die Nutzung. Sie gilt für alles, auch für claude.ai und das Handy."
                : feld.nutzung.abo ? "Claude verrät die Nutzung gerade nicht. Rastona fragt später noch einmal."
                : "Die Nutzung steht hier, sobald Claude Code auf diesem Rechner mit deinem Claude-Abo angemeldet ist."
        }
        Umschalter { text: "Nutzung anzeigen"; checked: feld.karte.o.nutzung; onToggled: feld.karte.setze("nutzung", checked) }
        Knopf { text: "Nutzung auf claude.ai ansehen"; padding: 6; onClicked: Widgets.oeffne("", "https://claude.ai/settings/usage") }
        Schrift { Layout.topMargin: 6; text: "claude.ai im Browser"; font.weight: Font.DemiBold; font.pixelSize: 13 }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Erlaube in den Einstellungen von claude.ai die Benachrichtigungen. Fragt der Browser nach, klick auf „Zulassen“. Was claude.ai dann meldet, steht auch hier." }
        Knopf { text: "claude.ai öffnen"; padding: 6; onClicked: Widgets.oeffne("", "https://claude.ai/settings") }
    }
    ColumnLayout {
        visible: feld.karte.einstellen && feld.verbunden
        spacing: 6
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Verbunden mit " + Widgets.allgemein.claude }
        Sicher { text: "Trennen"; onJa: Widgets.trenneClaude() }
    }
    ColumnLayout {
        visible: feld.karte.einstellen && !feld.verbunden && Widgets.allgemein.bastler
        spacing: 6
        Schrift { Layout.topMargin: 6; text: "Aus Vikunja"; font.weight: Font.DemiBold; font.pixelSize: 13 }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Schreibt Claude den Stand deiner Projekte in deine Aufgabenverwaltung Vikunja? Dann kann Rastona ihn auch dort lesen." }
        Eingabe { id: adresse; Layout.fillWidth: true; placeholderText: "Adresse deines Vikunja" }
        Knopf { text: "Seite für das Token öffnen"; padding: 6; enabled: feld.seite !== ""; onClicked: Widgets.oeffne("", feld.seite) }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Dort ist schon alles ausgefüllt. Klick auf den Knopf zum Erstellen, kopiere das Token und füge es hier ein." }
        Eingabe { id: geheim; Layout.fillWidth: true; placeholderText: "Token"; echoMode: TextInput.Password; onAccepted: if (weiter.enabled) feld.verbinde() }
        Knopf { id: weiter; betont: true; text: feld.wartet ? "Verbinde …" : "Verbinden"; enabled: !feld.wartet && adresse.text.trim() !== "" && geheim.text.trim() !== ""; onClicked: feld.verbinde() }
        Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; text: feld.meldung }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Die Zugangsdaten bleiben auf diesem Rechner, im Schlüsselbund. Rastona liest nur, es ändert nichts." }
    }
}
