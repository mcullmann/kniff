import QtQuick
import QtQuick.Layouts

// Eigene und fremde Kalender: an und aus, Farbe, neu verbinden, entfernen
ColumnLayout {
    id: feld
    property var vorlage: null
    property string meldung: ""
    property bool wartet: false
    spacing: 6
    // Was die Anbieter "iCal-Adresse" oder "CalDAV" nennen, steht hier in einfachen Schritten.
    readonly property var vorlagen: [
        { name: "Infomaniak", adresse: "https://sync.infomaniak.com", konto: true, hilfe: "Name: dein Infomaniak-Kürzel, zum Beispiel AB12345. Passwort: ein Anwendungspasswort aus deinem Infomaniak-Konto." },
        { name: "Google", adresse: "", konto: false, hilfe: "In Google Kalender: Einstellungen, dein Kalender, „Privatadresse im iCal-Format“ kopieren und hier einfügen." },
        { name: "iCloud", adresse: "https://caldav.icloud.com", konto: true, hilfe: "Name: deine Apple-Adresse. Passwort: ein App-Passwort aus deinem Apple-Konto." },
        { name: "Nextcloud", adresse: "https://", konto: true, hilfe: "Adresse deiner Nextcloud. Passwort: ein App-Passwort aus den Einstellungen unter „Sicherheit“." },
        { name: "Outlook", adresse: "", konto: false, hilfe: "In Outlook im Browser: Kalender veröffentlichen und den ICS-Link hier einfügen." },
        { name: "Andere", adresse: "", konto: true, hilfe: "Eine iCal-Adresse (oft mit .ics am Ende) oder ein CalDAV-Server. Name und Passwort nur, wenn der Kalender sie braucht." }
    ]
    Connections {
        target: Widgets
        function onVerbunden(wofuer, fehler) {
            if (wofuer !== "kalender") return;
            feld.wartet = false;
            feld.meldung = fehler;
            if (fehler === "") { feld.vorlage = null; passwort.text = ""; adresse.text = ""; }
        }
    }
    function verbinde() {
        wartet = true;
        meldung = "";
        Widgets.verbindeKalender(adresse.text, nutzer.visible ? nutzer.text : "", passwort.visible ? passwort.text : "");
    }

    Repeater {
        model: Widgets.kalender
        RowLayout {
            id: k
            required property var modelData
            spacing: 8
            Rectangle {
                implicitWidth: 18; implicitHeight: 18; radius: 9
                color: k.modelData.farbe
                border.width: activeFocus ? 2 : 0
                border.color: Thema.text
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: "Farbe von " + k.modelData.name + " wechseln"
                Accessible.onPressAction: weiter()
                Keys.onSpacePressed: weiter()
                function weiter() { Widgets.kalenderSetzen(k.modelData.id, "farbe", Widgets.farben[(Widgets.farben.indexOf(k.modelData.farbe) + 1) % Widgets.farben.length]); }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: parent.weiter() }
            }
            ColumnLayout {
                spacing: 0
                Schrift { Layout.fillWidth: true; text: k.modelData.name; elide: Text.ElideRight }
                Schrift { Layout.fillWidth: true; text: k.modelData.fehler || k.modelData.wo; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben }
            }
            Umschalter { checked: k.modelData.an; onToggled: Widgets.kalenderSetzen(k.modelData.id, "an", checked); Accessible.name: k.modelData.name }
            Sicher { text: "Kalender entfernen"; onJa: Widgets.kalenderWeg(k.modelData.id) }
        }
    }
    RowLayout {
        spacing: 8
        Rectangle { implicitWidth: 18; implicitHeight: 18; radius: 9; color: "#e0533d" }
        Schrift { text: "Feiertage" }
        Auswahl {
            Layout.fillWidth: true
            Accessible.name: "Feiertage"
            model: Widgets.laender
            textRole: "text"
            currentIndex: Widgets.laender.findIndex(l => l.kennung === Widgets.allgemein.land)
            onActivated: i => Widgets.allgemeinSetzen("land", Widgets.laender[i].kennung)
        }
    }
    Schrift { text: "Kalender verbinden"; color: Thema.neben; Layout.topMargin: 4 }
    Flow {
        Layout.fillWidth: true
        spacing: 6
        Repeater {
            model: feld.vorlagen
            Knopf {
                required property var modelData
                text: modelData.name
                padding: 6
                betont: feld.vorlage === modelData
                onClicked: { feld.vorlage = modelData; feld.meldung = ""; adresse.text = modelData.adresse; adresse.forceActiveFocus(); }
            }
        }
        Knopf { text: "Datei"; padding: 6; onClicked: Widgets.kalenderDatei() }
        Repeater {
            model: Widgets.moeglich.kalenderkonten || []
            Knopf {
                required property var modelData
                text: modelData.name + ": " + modelData.wer
                padding: 6
                onClicked: { feld.vorlage = null; feld.wartet = true; feld.meldung = ""; Widgets.kalenderAusKonto(modelData.pfad); }
            }
        }
    }
    ColumnLayout {
        visible: feld.vorlage !== null
        spacing: 6
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: feld.vorlage ? feld.vorlage.hilfe : "" }
        Eingabe { id: adresse; Layout.fillWidth: true; placeholderText: "Adresse"; onAccepted: if (weiter.enabled) feld.verbinde() }
        Eingabe { id: nutzer; visible: feld.vorlage !== null && feld.vorlage.konto; Layout.fillWidth: true; placeholderText: "Name" }
        Eingabe { id: passwort; visible: nutzer.visible; Layout.fillWidth: true; placeholderText: "Passwort"; echoMode: TextInput.Password; onAccepted: if (weiter.enabled) feld.verbinde() }
        Knopf { id: weiter; text: feld.wartet ? "Verbinde …" : "Verbinden"; betont: true; enabled: !feld.wartet && adresse.text.length > 8; onClicked: feld.verbinde() }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Adresse und Passwort bleiben auf diesem Rechner, im Schlüsselbund. Rastona liest den Kalender nur." }
    }
    Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; text: feld.meldung }
}
