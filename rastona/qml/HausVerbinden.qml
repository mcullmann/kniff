import QtQuick
import QtQuick.Layouts

// Der Weg zu Home Assistant: gefundene Adresse anklicken, im Browser anmelden, fertig.
ColumnLayout {
    id: v
    required property var feld
    readonly property var lage: feld.lage
    property string fehler: ""
    property bool selbst: false
    spacing: 8
    Component.onCompleted: if (!lage.funde.length && !lage.meldet) Haus.suche()
    Connections { target: Haus; function onAngemeldet(fehler) { v.fehler = fehler; } }
    function los(adresse, token) { fehler = ""; Haus.verbinde(adresse, token); }

    RowLayout {
        visible: !v.lage.meldet
        spacing: 12
        Rectangle { Layout.alignment: Qt.AlignTop; implicitWidth: 44; implicitHeight: 44; radius: 22; color: Thema.akzent; Bild { anchors.centerIn: parent; width: 26; height: 26; zeichen: "haus"; farbe: Thema.akzenttext } }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Lampen, Heizung, Saugroboter und mehr von hier aus bedienen. Dafür brauchst du zuhause das Programm Home Assistant." }
    }
    Schrift { visible: v.lage.sucht; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Suche Home Assistant bei dir zuhause …" }
    Repeater {
        model: v.lage.meldet ? [] : v.lage.funde
        Knopf { required property string modelData; Layout.fillWidth: true; mittig: true; betont: true; text: "Verbinden"; Accessible.name: "Verbinden mit " + modelData; onClicked: v.los(modelData, "") }
    }
    Schrift { visible: !v.lage.meldet && v.lage.funde.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Gefunden: " + v.lage.funde.join(", ") }
    Schrift { visible: !v.lage.meldet && !v.lage.sucht && !v.lage.funde.length; Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Von allein habe ich es nicht gefunden. Wie heißt die Adresse, unter der du Home Assistant im Browser öffnest?" }
    Knopf { visible: !v.lage.meldet && v.lage.funde.length > 0 && !v.selbst; padding: 6; text: "Andere Adresse"; onClicked: v.selbst = true }
    ColumnLayout {
        visible: !v.lage.meldet && (v.selbst || !v.lage.sucht && !v.lage.funde.length)
        spacing: 6
        Eingabe { id: adresse; Layout.fillWidth: true; placeholderText: "homeassistant.local"; Accessible.name: "Adresse von Home Assistant"; onAccepted: if (text.trim() !== "") v.los(text, token.text) }
        Eingabe { id: token; visible: Widgets.allgemein.bastler; Layout.fillWidth: true; placeholderText: "Langlebiges Zugriffstoken (muss nicht sein)"; Accessible.name: placeholderText; echoMode: TextInput.Password; onAccepted: if (adresse.text.trim() !== "") v.los(adresse.text, text) }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Knopf { betont: true; text: "Verbinden"; enabled: adresse.text.trim() !== ""; onClicked: v.los(adresse.text, token.text) }
            Knopf { text: "Noch einmal suchen"; onClicked: { v.selbst = false; Haus.suche(); } }
        }
    }
    Schrift { visible: v.lage.meldet; Layout.fillWidth: true; wrapMode: Text.Wrap; text: v.lage.anmeldeseite !== "" ? "Dein Browser zeigt jetzt die Anmeldung von Home Assistant. Melde dich dort an, dann geht es hier von allein weiter." : "Verbinde …" }
    Flow {
        visible: v.lage.meldet
        Layout.fillWidth: true
        spacing: 6
        Knopf { visible: v.lage.anmeldeseite !== ""; padding: 6; text: "Seite noch einmal öffnen"; onClicked: Widgets.oeffne("", v.lage.anmeldeseite) }
        Knopf { padding: 6; text: "Abbrechen"; onClicked: Haus.brichAb() }
    }
    Schrift { visible: text !== "" && !v.lage.meldet; Layout.fillWidth: true; wrapMode: Text.Wrap; text: v.fehler; color: "#e0533d" }
    Schrift { visible: !v.lage.meldet; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Dein Passwort sieht nur Home Assistant selbst, nicht Rastona." }
}
