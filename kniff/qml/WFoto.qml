import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: ""
    readonly property var bilder: karte.daten.bilder || []
    // Ab Werk jede Stunde ein anderes Bild; ein Klick blättert weiter.
    property int weiter: 0
    readonly property int nr: bilder.length ? (Math.floor(karte.zeit.jetzt.getTime() / 6e4 / feld.karte.o.wechsel) + weiter) % bilder.length : 0
    Rectangle {
        visible: !feld.karte.einstellen && feld.bilder.length > 0
        Layout.fillWidth: true
        implicitHeight: feld.karte.raum || feld.karte.o.hoehe
        color: Qt.alpha(Thema.text, .08)
        Image {
            anchors.fill: parent
            source: feld.bilder.length ? "file://" + feld.bilder[feld.nr].split("/").map(encodeURIComponent).join("/") : ""
            sourceSize.width: 720
            fillMode: feld.karte.o.ganz ? Image.PreserveAspectFit : Image.PreserveAspectCrop
            asynchronous: true
            autoTransform: true
        }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: feld.weiter += 1; onDoubleClicked: Widgets.oeffne(feld.bilder[feld.nr], "") }
    }
    WidgetTipp {
        kennung: "widget-foto"
        passt: !feld.karte.einstellen && feld.karte.raum === 0 && feld.bilder.length > 0 && feld.karte.o.ordner === ""
        text: "Das sind Bilder aus deinem Ordner „Bilder“. Du kannst auch einen anderen aussuchen."
        knopf: "Ordner wählen"
        onGedrueckt: Widgets.ordnerWaehlen(feld.karte.kennung, "ordner")
    }
    Knopf { visible: feld.karte.einstellen || !!feld.karte.daten.fehler; text: "Ordner mit Bildern wählen"; bild: "ordner"; onClicked: Widgets.ordnerWaehlen(feld.karte.kennung, "ordner") }
    Schrift { visible: feld.karte.einstellen && text !== ""; Layout.fillWidth: true; elide: Text.ElideMiddle; font.pixelSize: 12; color: Thema.neben; text: feld.karte.o.ordner }
}
