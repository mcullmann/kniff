import QtQuick
import QtQuick.Layouts
import QtQuick.Window

// Sprachsteuerung: was Rastona gehört hat und daraufhin tut. Nimmt nie die Tastatur weg.
// Hört der Rechner dauernd zu, steht hier immer ein kleines Zeichen; ein Klick darauf beendet das.
Window {
    id: fenster
    required property var lage
    readonly property var s: JSON.parse(Sprache.stand)
    readonly property bool karte: s.offen
    readonly property real mass: Math.max(1, Math.min(Thema.mass, (lage.frei.width - 20) / 480))
    title: "Rastona-Sprachfeld"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    width: karte ? Math.round(480 * mass) + 48 : Math.ceil(zeichen.implicitWidth * mass) + 48
    height: Math.min(Math.ceil((karte ? spalte.implicitHeight + 28 : 34) * mass) + 48, lage.frei.height)
    x: lage.frei.x + (lage.frei.width - width) / 2
    // Eine offene Klappe bleibt frei: Dann rückt das Zeichen nach oben.
    y: K.modus !== "" ? lage.frei.y - 16 : lage.frei.y + lage.frei.height - height + 16
    visible: (karte || s.lauscht) && !s.verdeckt && !Spiel.stand.an
    Ansage { an: fenster.visible && fenster.karte; text: fenster.s.text }
    Kasten {
        anchors.fill: parent
        anchors.margins: 24
        // ---- Nur das Zeichen
        Item {
            visible: !fenster.karte
            anchors.fill: parent
            RowLayout {
                id: zeichen
                scale: fenster.mass
                transformOrigin: Item.TopLeft
                height: 34
                spacing: 8
                Item { implicitWidth: 4 }
                Rectangle { implicitWidth: 10; implicitHeight: 10; radius: 5; color: "#e5484d" }
                Schrift { text: "Ich höre zu. Sag „" + fenster.s.wort + "“."; font.pixelSize: 13 }
                Item { implicitWidth: 4 }
            }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; Accessible.role: Accessible.Button; Accessible.name: "Zuhören beenden"; onClicked: R.setze("sprache.immer", false) }
        }
        // ---- Karte
        ColumnLayout {
            id: spalte
            visible: fenster.karte
            x: 18 * fenster.mass; y: 14 * fenster.mass
            width: 444
            scale: fenster.mass
            transformOrigin: Item.TopLeft
            spacing: 10
            RowLayout {
                spacing: 8
                Bild { Layout.preferredWidth: 18; Layout.preferredHeight: 18; zeichen: fenster.s.wer ? "ki" : "mikrofon" }
                Schrift {
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                    maximumLineCount: 2
                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                    color: Thema.neben
                    text: fenster.s.wer ? fenster.s.wer + " sagt:" : fenster.s.gehoert ? fenster.s.gehoert : "Sprachsteuerung"
                }
                Bildknopf { bild: "zu"; groesse: 14; padding: 6; text: "Schließen"; onClicked: Sprache.zu() }
            }
            Rollfeld {
                id: rolle
                visible: fenster.s.text !== ""
                Layout.fillWidth: true
                implicitHeight: Math.min(inhalt.implicitHeight, 300)
                Schrift { id: inhalt; width: rolle.availableWidth; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.pixelSize: 17; text: fenster.s.text }
            }
            Sprachbeispiele { visible: fenster.s.art === "hilfe"; Layout.fillWidth: true }
            Repeater {
                model: fenster.s.wahl
                Zeile {
                    id: wahl
                    required property string modelData
                    required property int index
                    Layout.fillWidth: true
                    text: (index + 1) + ". " + modelData
                    onClicked: Sprache.waehle(index + 1)
                    contentItem: RowLayout {
                        spacing: 10
                        Rectangle {
                            implicitWidth: 24; implicitHeight: 24; radius: 6; color: Thema.akzent
                            Schrift { anchors.centerIn: parent; text: wahl.index + 1; color: Thema.akzenttext; font.weight: Font.Bold }
                        }
                        Schrift { Layout.fillWidth: true; elide: Text.ElideMiddle; textFormat: Text.PlainText; text: wahl.modelData }
                    }
                }
            }
            RowLayout {
                visible: fenster.s.art === "frage"
                spacing: 8
                Knopf { text: "Ja"; betont: true; onClicked: Sprache.ja() }
                Knopf { text: "Nein"; onClicked: Sprache.zu() }
                Schrift { Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Thema.neben; text: "Oder sag „Ja“ oder „Nein“." }
            }
        }
    }
}
