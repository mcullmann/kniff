import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: ""
    readonly property var bilder: karte.daten.bilder || []
    // Jede Stunde ein anderes Bild; ein Klick blättert weiter.
    property int weiter: 0
    readonly property int nr: bilder.length ? (Math.floor(karte.zeit.jetzt.getTime() / 36e5) + weiter) % bilder.length : 0
    Rectangle {
        visible: !feld.karte.einstellen && feld.bilder.length > 0
        Layout.fillWidth: true
        implicitHeight: 200
        color: Qt.alpha(Thema.text, .08)
        Image {
            anchors.fill: parent
            source: feld.bilder.length ? "file://" + feld.bilder[feld.nr].split("/").map(encodeURIComponent).join("/") : ""
            sourceSize.width: 720
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            autoTransform: true
        }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: feld.weiter += 1; onDoubleClicked: Widgets.oeffne(feld.bilder[feld.nr], "") }
    }
    Knopf { visible: feld.karte.einstellen || !!feld.karte.daten.fehler; text: "Ordner mit Bildern wählen"; bild: "ordner"; onClicked: Widgets.ordnerWaehlen(feld.karte.kennung, "ordner") }
    Schrift { visible: feld.karte.einstellen && text !== ""; Layout.fillWidth: true; elide: Text.ElideMiddle; font.pixelSize: 12; color: Thema.neben; text: feld.karte.o.ordner }
}
