import QtQuick
import QtQuick.Layouts
import ".."

// Was die KI zuletzt getan hat, neueste Zeile oben. Abgelehntes fällt auf.
Karte {
    id: karte
    property bool alles: false          // Experten sehen mehr Zeilen
    property bool fragt: false
    readonly property int anzahl: alles ? 40 : 8
    readonly property var p: JSON.parse(Ki.protokollzeilen)
    titel: "Zuletzt"
    rand: 14
    Timer { id: uhr; interval: 2000; running: karte.visible; repeat: true; triggeredOnStart: true; onTriggered: Ki.liesProtokoll(karte.anzahl, wichtig.checked) }
    onAnzahlChanged: uhr.restart()      // nicht sofort lesen: Die Zeilen werden gerade erst neu gebunden
    Column {
        width: parent.width
        spacing: 7
        Schrift { visible: karte.p.zeilen.length === 0; width: parent.width; wrapMode: Text.WordWrap; color: Thema.neben; text: "Hier steht noch nichts. Sobald ein Helfer läuft, siehst du, was er tut." }
        Umschalter { id: wichtig; text: "Nur das Wichtigste"; onToggled: uhr.restart() }
        Repeater {
            model: karte.p.zeilen.slice(0, karte.anzahl)
            Item {
                id: zeile
                required property var modelData
                width: parent.width
                height: Math.max(wann.implicitHeight, was.implicitHeight)
                Schrift { id: wann; width: 118; font.pixelSize: 12; topPadding: 2; color: Thema.neben; text: zeile.modelData.zeit.slice(8, 10) + "." + zeile.modelData.zeit.slice(5, 7) + ". " + zeile.modelData.zeit.slice(11) }
                Bild { visible: zeile.modelData.art === "warnung"; x: 122; y: 2; width: 15; height: 15; zeichen: "schild"; farbe: Thema.akzent }
                Schrift { id: was; x: 144; width: parent.width - x; wrapMode: Text.Wrap; textFormat: Text.PlainText; maximumLineCount: 4; elide: Text.ElideRight; font.weight: zeile.modelData.art === "warnung" ? Font.DemiBold : Font.Normal; text: zeile.modelData.text }
            }
        }
        Schrift { visible: karte.p.mitschnitte.length > 0; topPadding: 6; font.weight: Font.DemiBold; text: "Aufgenommene Gespräche" }
        Flow {
            visible: karte.p.mitschnitte.length > 0
            width: parent.width
            spacing: 6
            Repeater {
                model: karte.p.mitschnitte.slice(0, karte.alles ? 20 : 3)
                Knopf { required property string modelData; text: modelData.slice(8, 10) + "." + modelData.slice(5, 7) + ". " + modelData.slice(11, 16).replace("-", ":") + modelData.slice(19); Accessible.name: "Gespräch ansehen: " + text; onClicked: Ki.spieleMitschnitt(modelData) }
            }
        }
        Flow {
            visible: karte.p.zeilen.length > 0
            width: parent.width
            topPadding: 6
            spacing: 8
            Knopf { visible: !karte.fragt; text: "Alles ansehen"; onClicked: Ki.protokoll() }
            Knopf { visible: !karte.fragt; text: "Leeren"; bild: "muell"; onClicked: karte.fragt = true }
            Schrift { visible: karte.fragt; topPadding: 7; text: "Protokoll und aufgenommene Gespräche löschen?" }
            Knopf { visible: karte.fragt; text: "Ja, löschen"; onClicked: { karte.fragt = false; Ki.leereProtokoll(); } }
            Knopf { visible: karte.fragt; text: "Nein"; betont: true; onClicked: karte.fragt = false }
        }
    }
}
