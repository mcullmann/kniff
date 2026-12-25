import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property var quelle: Widgets.quellen.find(q => q.id === karte.o.quelle) || null
    readonly property string titel: quelle ? quelle.name : "Letzte Änderungen"
    readonly property var liste: karte.daten.liste || []
    property int anzahl: 6
    property string neu: ""             // Dienst, der gerade verbunden wird
    property string meldung: ""
    property bool wartet: false
    readonly property var dienste: ({
        kdrive: { name: "kDrive", hilfe: "Öffne kDrive im Browser und kopiere die Adresse. Das Token erstellst du auf der Seite von Infomaniak mit dem Bereich „drive“.",
                  seite: "https://manager.infomaniak.com/v3/ng/accounts/token/list", adresse: "Adresse deines kDrive", geheim: "Token" },
        nextcloud: { name: "Nextcloud", hilfe: "Passwort: ein App-Passwort aus den Einstellungen deiner Nextcloud unter „Sicherheit“.", seite: "", adresse: "Adresse deiner Nextcloud", geheim: "App-Passwort" }
    })
    spacing: 4
    Connections {
        target: Widgets
        function onVerbunden(wofuer, fehler) {
            if (wofuer !== "speicher") return;
            feld.wartet = false;
            feld.meldung = fehler;
            if (fehler === "" && feld.neu !== "") { feld.neu = ""; geheim.text = ""; feld.karte.einstellen = false; }
        }
    }
    function verbinde() {
        wartet = true;
        meldung = "";
        Widgets.verbindeSpeicher(neu, adresse.text, nutzer.text, geheim.text, karte.kennung);
    }

    Schrift {
        visible: !feld.karte.einstellen && feld.liste.length === 0 && !feld.karte.daten.fehler
        text: feld.karte.daten.laedt || !feld.karte.daten.stand ? "Schaue nach …" : "Keine Dateien gefunden."
        color: Thema.neben
    }
    Repeater {
        model: feld.karte.einstellen ? [] : feld.liste.slice(0, feld.anzahl)
        Zeile {
            id: datei
            required property var modelData
            Layout.fillWidth: true
            Layout.leftMargin: -6
            Layout.rightMargin: -6
            padding: 5
            leftPadding: 6
            rightPadding: 6
            text: modelData.name
            onClicked: Widgets.oeffne(modelData.pfad, modelData.link)
            contentItem: RowLayout {
                spacing: 10
                Bild { Layout.preferredWidth: 26; Layout.preferredHeight: 26; symbol: Widgets.dateibild(datei.modelData.name) }
                ColumnLayout {
                    spacing: 0
                    Schrift { Layout.fillWidth: true; text: datei.modelData.name; elide: Text.ElideMiddle }
                    Schrift {
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                        font.pixelSize: 12
                        color: Thema.neben
                        text: [Worte.vor(datei.modelData.zeit, feld.karte.zeit.jetzt), datei.modelData.wer ? "von " + datei.modelData.wer : "",
                               feld.quelle ? datei.modelData.wo : datei.modelData.quelle === "Dieser Rechner" ? datei.modelData.wo : datei.modelData.quelle].filter(x => x).join("  ·  ")
                    }
                }
                Bildknopf { visible: datei.hovered && datei.modelData.pfad !== ""; bild: "ordner"; groesse: 15; padding: 5; text: "Ordner öffnen"; onClicked: Widgets.oeffne(datei.modelData.pfad.replace(/\/[^\/]*$/, ""), "") }
            }
        }
    }
    Knopf { visible: !feld.karte.einstellen && feld.liste.length > feld.anzahl; text: "Mehr zeigen"; padding: 5; onClicked: feld.anzahl += 10 }

    ColumnLayout {
        visible: feld.karte.einstellen && feld.neu === ""
        spacing: 2
        Wahlzeile { text: "Alle meine Speicher"; dazu: "Verbundene Speicher und Ordner, die sich selbst abgleichen"; bild: "stapel"; gewaehlt: feld.karte.o.quelle === "alle"; onClicked: { feld.karte.setze("quelle", "alle"); feld.karte.einstellen = false; } }
        Repeater {
            model: Widgets.quellen
            Wahlzeile {
                required property var modelData
                text: modelData.name
                dazu: modelData.art === "hier" ? "Dokumente, Downloads, Bilder" : modelData.wer || (modelData.art === "ordner" ? modelData.pfad : modelData.adresse || "")
                bild: modelData.art === "hier" ? "kabel" : modelData.art === "ordner" ? "ordner" : "wolke"
                gewaehlt: feld.karte.o.quelle === modelData.id
                entfernbar: modelData.verbunden === true
                onEntfernen: Widgets.speicherWeg(modelData.id)
                onClicked: { feld.karte.setze("quelle", modelData.id); feld.karte.einstellen = false; }
            }
        }
        Schrift { Layout.topMargin: 6; text: "Speicher verbinden"; color: Thema.neben }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Knopf { text: "kDrive"; padding: 5; onClicked: { feld.neu = "kdrive"; feld.meldung = ""; } }
            Knopf { text: "Dropbox"; padding: 5; onClicked: { if (Widgets.moeglich.rclone) { feld.meldung = "Dein Browser öffnet die Anmeldung von Dropbox."; Widgets.verbindeDropbox(feld.karte.kennung); } else feld.meldung = "Dafür fehlt das Paket rclone. Hast du das Programm von Dropbox, erscheint sein Ordner hier von allein."; } }
            Knopf { text: "Google Drive"; padding: 5; onClicked: feld.konten() }
            Knopf { text: "OneDrive"; padding: 5; onClicked: feld.konten() }
            Knopf { text: "Nextcloud"; padding: 5; onClicked: { feld.neu = "nextcloud"; feld.meldung = ""; } }
            Knopf { text: "Ordner"; padding: 5; bild: "ordner"; onClicked: Widgets.ordnerWaehlen(feld.karte.kennung, "quelle") }
        }
    }
    function konten() {
        if (Widgets.moeglich.onlinekonten) Widgets.onlineKonten();
        else meldung = "Dafür fehlt das Paket gnome-online-accounts-gtk. Darin meldest du dich einmal an, dann erscheint der Speicher hier.";
    }
    ColumnLayout {
        id: formular
        readonly property var dienst: feld.dienste[feld.neu] || null
        visible: feld.karte.einstellen && dienst !== null
        spacing: 6
        Schrift { text: formular.dienst ? formular.dienst.name + " verbinden" : ""; font.weight: Font.DemiBold }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: formular.dienst ? formular.dienst.hilfe : "" }
        Knopf { visible: formular.dienst !== null && formular.dienst.seite !== ""; text: "Seite für das Token öffnen"; padding: 5; onClicked: Widgets.oeffne("", formular.dienst.seite) }
        Eingabe { id: adresse; Layout.fillWidth: true; placeholderText: formular.dienst ? formular.dienst.adresse : "" }
        Eingabe { id: nutzer; visible: feld.neu === "nextcloud"; Layout.fillWidth: true; placeholderText: "Name" }
        Eingabe { id: geheim; Layout.fillWidth: true; placeholderText: formular.dienst ? formular.dienst.geheim : ""; echoMode: TextInput.Password; onAccepted: if (weiter.enabled) feld.verbinde() }
        RowLayout {
            Knopf { id: weiter; betont: true; text: feld.wartet ? "Verbinde …" : "Verbinden"; enabled: !feld.wartet && adresse.text !== "" && geheim.text !== "" && (!nutzer.visible || nutzer.text !== ""); onClicked: feld.verbinde() }
            Knopf { text: "Zurück"; onClicked: { feld.neu = ""; feld.meldung = ""; geheim.text = ""; } }
        }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Die Zugangsdaten bleiben auf diesem Rechner, im Schlüsselbund. Kniff liest nur, es ändert nichts." }
    }
    Schrift { visible: text !== "" && feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; text: feld.meldung }
}
