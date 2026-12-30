import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

// Was Claude in den Projekten wissen will und was fertig ist. Der Stand kommt aus Vikunja, dorthin schreibt ihn Claude.
ColumnLayout {
    id: feld
    required property var karte
    readonly property bool verbunden: Widgets.allgemein.claude !== ""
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

    Schrift { visible: !feld.verbunden && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Hier steht, in welchem Projekt Claude fertig ist oder etwas von dir wissen will." }
    Knopf { visible: !feld.verbunden && !feld.karte.einstellen; betont: true; bild: "plus"; text: "Verbinden"; onClicked: feld.karte.einstellen = true }
    Schrift {
        visible: feld.verbunden && !feld.karte.einstellen && !feld.fragen.length && !feld.fertige.length && Widgets.claude.fehler === ""
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Thema.neben
        text: Widgets.claude.geholt ? "Nichts Neues." : "Schaue nach …"
    }
    Repeater {
        model: feld.karte.einstellen ? [] : feld.fragen.concat(feld.fertige.slice(0, feld.anzahl))
        ColumnLayout {
            id: eintrag
            required property var modelData
            readonly property bool frage: modelData.art === "frage"
            readonly property bool auf: feld.offen === modelData.id
            Layout.fillWidth: true
            spacing: 4
            Zeile {
                Layout.fillWidth: true
                Layout.leftMargin: -6
                Layout.rightMargin: -6
                padding: 5
                leftPadding: 6
                text: eintrag.modelData.projekt
                Accessible.name: (eintrag.frage ? "Frage" : "Fertig") + ", " + eintrag.modelData.projekt + ": " + eintrag.modelData.text
                onClicked: feld.offen = eintrag.auf ? "" : eintrag.modelData.id
                contentItem: RowLayout {
                    spacing: 9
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
                            Schrift { Layout.fillWidth: true; text: eintrag.modelData.projekt; font.weight: Font.DemiBold; font.pixelSize: 13; elide: Text.ElideRight }
                            Schrift { text: Worte.vor(eintrag.modelData.zeit, feld.karte.zeit.jetzt); font.pixelSize: 12; color: Thema.neben }
                        }
                        Schrift { Layout.fillWidth: true; text: eintrag.modelData.text; textFormat: Text.PlainText; wrapMode: Text.Wrap; maximumLineCount: eintrag.auf ? 100 : 2; elide: Text.ElideRight; font.pixelSize: 13 }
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
                Knopf { text: "In Vikunja öffnen"; padding: 5; onClicked: Widgets.oeffne("", eintrag.modelData.link) }
                Knopf { text: "Ausblenden"; padding: 5; onClicked: Widgets.claudeGelesen(eintrag.modelData.id) }
            }
        }
    }
    Knopf { visible: !feld.karte.einstellen && feld.fertige.length > feld.anzahl; text: "Mehr zeigen"; padding: 5; onClicked: feld.mehr += 10 }
    Schrift { visible: text !== "" && feld.verbunden && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: Widgets.claude.fehler }

    ColumnLayout {
        visible: feld.karte.einstellen && feld.verbunden
        spacing: 6
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Verbunden mit " + Widgets.allgemein.claude }
        Sicher { text: "Trennen"; onJa: Widgets.trenneClaude() }
    }
    ColumnLayout {
        visible: feld.karte.einstellen && !feld.verbunden
        spacing: 6
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Claude schreibt den Stand deiner Projekte in deine Aufgabenverwaltung Vikunja. Rastona liest ihn dort." }
        Eingabe { id: adresse; Layout.fillWidth: true; placeholderText: "Adresse deines Vikunja" }
        Knopf { text: "Seite für das Token öffnen"; padding: 5; enabled: feld.seite !== ""; onClicked: Widgets.oeffne("", feld.seite) }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Dort ist schon alles ausgefüllt. Klick auf den Knopf zum Erstellen, kopiere das Token und füge es hier ein." }
        Eingabe { id: geheim; Layout.fillWidth: true; placeholderText: "Token"; echoMode: TextInput.Password; onAccepted: if (weiter.enabled) feld.verbinde() }
        Knopf { id: weiter; betont: true; text: feld.wartet ? "Verbinde …" : "Verbinden"; enabled: !feld.wartet && adresse.text.trim() !== "" && geheim.text.trim() !== ""; onClicked: feld.verbinde() }
        Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; text: feld.meldung }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Die Zugangsdaten bleiben auf diesem Rechner, im Schlüsselbund. Rastona liest nur, es ändert nichts." }
    }
}
