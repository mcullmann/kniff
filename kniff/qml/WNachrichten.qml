import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: karte.daten.name || "Schlagzeilen"
    property int anzahl: 5
    readonly property var liste: karte.daten.liste || []
    spacing: 2
    Schrift { visible: !feld.karte.einstellen && !feld.liste.length && !!feld.karte.daten.laedt; text: "Schaue nach …"; color: Thema.neben }
    Repeater {
        model: feld.karte.einstellen ? [] : feld.liste.slice(0, feld.anzahl)
        Zeile {
            id: zeile
            required property var modelData
            Layout.fillWidth: true
            Layout.leftMargin: -6
            Layout.rightMargin: -6
            padding: 5
            leftPadding: 6
            text: modelData.titel
            onClicked: Widgets.oeffne("", modelData.link)
            contentItem: ColumnLayout {
                spacing: 0
                Schrift { Layout.fillWidth: true; text: zeile.modelData.titel; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; font.pixelSize: 13 }
                Schrift { visible: text !== ""; text: Worte.vor(zeile.modelData.zeit, feld.karte.zeit.jetzt); font.pixelSize: 12; color: Thema.neben }
            }
        }
    }
    Knopf { visible: !feld.karte.einstellen && feld.liste.length > feld.anzahl; text: "Mehr zeigen"; padding: 5; onClicked: feld.anzahl += 10 }
    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 6
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; font.pixelSize: 12; text: "Viele Seiten bieten ihre Schlagzeilen als RSS an. Füge hier die RSS-Adresse ein." }
        Eingabe { id: adresse; Layout.fillWidth: true; placeholderText: "RSS-Adresse"; Component.onCompleted: text = feld.karte.o.adresse; onAccepted: weiter.clicked() }
        Knopf { id: weiter; text: "Übernehmen"; betont: true; onClicked: { feld.karte.setze("adresse", adresse.text.trim()); feld.karte.einstellen = false; } }
    }
}
