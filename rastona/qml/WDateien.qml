import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property var quelle: Widgets.quellen.find(q => q.id === karte.o.quelle) || null
    readonly property bool zwei: karte.o.zwei
    readonly property bool nebeneinander: zwei && !karte.o.unter && width >= 380       // auf schmalen Karten stehen die Hälften untereinander
    property string fehlt: ""           // Paket, das ein Dienst noch braucht
    readonly property string titel: quelle && !zwei ? quelle.name : "Letzte Änderungen"
    readonly property bool eigeneFehler: true
    property bool rechts: false         // welche Hälfte gerade eingestellt wird
    readonly property string was: zwei && rechts ? "quelle2" : "quelle"
    readonly property string fuer: karte.kennung + (zwei && rechts ? "/2" : "")
    function nimm(kennung) { karte.setze(was, kennung); if (!zwei) karte.einstellen = false; }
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
            feld.fehlt = "";
            feld.meldung = fehler;
            if (fehler === "" && feld.neu !== "") { feld.neu = ""; geheim.text = ""; if (!feld.zwei) feld.karte.einstellen = false; }
        }
    }
    function verbinde() {
        wartet = true;
        meldung = "";
        Widgets.verbindeSpeicher(neu, adresse.text, nutzer.text, geheim.text, fuer);
    }

    WidgetTipp {
        kennung: "widget-speicher"
        // Nicht gleichzeitig mit dem Kalendertipp, und nur, wenn hier noch gar kein Speicher aus dem Netz steht
        passt: !feld.karte.einstellen && Widgets.quellen.length > 0 && Widgets.quellen.every(q => q.art === "hier") && K.gelernt.includes("widget-kalender")
        text: "Liegen deine Dateien auch bei kDrive, Dropbox, Google Drive oder OneDrive? Dann siehst du hier, was sich dort ändert."
        knopf: "Speicher verbinden"
        onGedrueckt: feld.karte.einstellen = true
    }
    GridLayout {
        visible: !feld.karte.einstellen
        columns: feld.nebeneinander ? 3 : 1
        columnSpacing: 12
        rowSpacing: 10
        DateiListe { karte: feld.karte; kopf: feld.zwei; schmal: feld.nebeneinander; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop }
        Rectangle {
            visible: feld.zwei
            Layout.fillHeight: feld.nebeneinander
            Layout.fillWidth: !feld.nebeneinander
            implicitWidth: 1; implicitHeight: 1
            color: Qt.alpha(Thema.text, .25)
        }
        Loader {
            active: feld.zwei
            visible: active
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            sourceComponent: DateiListe { karte: feld.karte; teil: "/2"; kopf: true; schmal: feld.nebeneinander }
        }
    }

    ColumnLayout {
        visible: feld.karte.einstellen && feld.neu === ""
        spacing: 2
        Umschalter { text: "Zwei Speicher nebeneinander"; checked: feld.zwei; onToggled: { feld.rechts = false; Widgets.zweiHaelften(feld.karte.kennung, checked); } }
        RowLayout {
            visible: feld.zwei
            Layout.topMargin: 4
            Layout.bottomMargin: 4
            spacing: 6
            Repeater {
                model: feld.nebeneinander ? ["Links", "Rechts"] : ["Oben", "Unten"]
                Knopf {
                    required property string modelData
                    required property int index
                    readonly property string kennung: index ? feld.karte.o.quelle2 : feld.karte.o.quelle
                    readonly property var q: Widgets.quellen.find(q => q.id === kennung) || null
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    text: modelData + ": " + (q ? q.name : kennung === "alle" ? "alle" : "leer")
                    betont: feld.rechts === (index === 1)
                    onClicked: feld.rechts = index === 1
                }
            }
        }
        Wahlzeile { text: "Alle meine Speicher"; dazu: "Verbundene Speicher und Ordner, die sich selbst abgleichen"; bild: "stapel"; gewaehlt: feld.karte.o[feld.was] === "alle"; onClicked: feld.nimm("alle") }
        Repeater {
            model: Widgets.quellen
            Wahlzeile {
                required property var modelData
                text: modelData.name
                dazu: modelData.art === "hier" ? "Dokumente, Downloads, Bilder" : modelData.wer || (modelData.art === "ordner" ? modelData.pfad : modelData.adresse || "")
                bild: modelData.art === "hier" ? "laptop" : modelData.art === "ordner" ? "ordner" : "wolke"
                gewaehlt: feld.karte.o[feld.was] === modelData.id
                entfernbar: modelData.verbunden === true
                onEntfernen: Widgets.speicherWeg(modelData.id)
                onClicked: feld.nimm(modelData.id)
            }
        }
        Schrift { Layout.topMargin: 6; text: "Speicher verbinden"; color: Thema.neben }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Knopf { text: "kDrive"; padding: 5; onClicked: { feld.neu = "kdrive"; feld.meldung = ""; } }
            Knopf { text: "Dropbox"; padding: 5; onClicked: { if (Widgets.moeglich.rclone) { feld.meldung = "Dein Browser öffnet die Anmeldung von Dropbox."; Widgets.verbindeDropbox(feld.fuer); } else { feld.fehlt = "rclone"; feld.meldung = "Dafür braucht dein Rechner noch ein kleines Programm (rclone). Hast du das Programm von Dropbox, erscheint sein Ordner hier von allein."; } } }
            Knopf { text: "Google Drive"; padding: 5; onClicked: feld.konten() }
            Knopf { text: "OneDrive"; padding: 5; onClicked: feld.konten() }
            Knopf { text: "Nextcloud"; padding: 5; onClicked: { feld.neu = "nextcloud"; feld.meldung = ""; } }
            Knopf { text: "Ordner"; padding: 5; bild: "ordner"; onClicked: Widgets.ordnerWaehlen(feld.fuer, "quelle") }
        }
    }
    function konten() {
        if (Widgets.moeglich.onlinekonten) Widgets.onlineKonten();
        else { fehlt = "gnome-online-accounts-gtk"; meldung = "Dafür braucht dein Rechner noch ein kleines Programm (Online-Konten). Darin meldest du dich einmal an, dann erscheint der Speicher hier."; }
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
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Die Zugangsdaten bleiben auf diesem Rechner, im Schlüsselbund. Rastona liest nur, es ändert nichts." }
    }
    Schrift { visible: text !== "" && feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; text: feld.meldung }
    Knopf { visible: feld.fehlt !== "" && feld.karte.einstellen; text: Widgets.richtetEin ? "Wird eingerichtet …" : "Einrichten"; betont: true; enabled: !Widgets.richtetEin; onClicked: Widgets.richteEin(feld.fehlt) }
    Connections { target: Widgets; function onQuellenGeaendert() { if (feld.fehlt === "rclone" ? Widgets.moeglich.rclone : feld.fehlt && Widgets.moeglich.onlinekonten) { feld.fehlt = ""; feld.meldung = "Fertig. Tippe den Speicher jetzt noch einmal an."; } } }
}
