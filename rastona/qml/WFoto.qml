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
    property int richtung: 1
    function blaettere(um) { richtung = um; weiter += um + (um < 0 ? bilder.length : 0); }
    Rectangle {
        visible: !feld.karte.einstellen && feld.bilder.length > 0
        Layout.fillWidth: true
        implicitHeight: feld.karte.raum || feld.karte.o.hoehe
        color: Qt.alpha(Thema.text, .08)
        HoverHandler { id: maus; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: feld.blaettere(1) }
        // Das alte Bild bleibt stehen, bis das neue geladen ist und darüber einblendet.
        Image { id: altes; anchors.fill: parent; sourceSize.width: 720; fillMode: neues.fillMode; autoTransform: true; opacity: 1 - neues.opacity }
        Image {
            id: neues
            anchors.fill: parent
            property int fehlt: 0       // Gelöschtes und Beschädigtes überspringen, aber nicht endlos
            property string zuletzt: ""
            onStatusChanged: {
                if (status === Image.Ready) { fehlt = 0; zuletzt = source; blende.restart(); }
                else if (status === Image.Error && fehlt++ < Math.min(feld.bilder.length, 20)) Qt.callLater(() => feld.blaettere(feld.richtung));
            }
            onSourceChanged: { if (status !== Image.Ready) { altes.source = zuletzt; opacity = 0; } }
            NumberAnimation on opacity { id: blende; running: false; from: 0; to: 1; duration: Thema.dauer * 3; onFinished: altes.source = "" }
            source: feld.bilder.length ? "file://" + feld.bilder[feld.nr].split("/").map(encodeURIComponent).join("/") : ""
            sourceSize.width: 720
            fillMode: feld.karte.o.ganz ? Image.PreserveAspectFit : Image.PreserveAspectCrop
            asynchronous: true
            autoTransform: true
        }
        Row {
            anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter; margins: 6 }
            opacity: maus.hovered || Array.from(children).some(g => g.k && g.k.activeFocus) ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            component Griff: Rectangle { property alias k: k; width: 34; height: 30; radius: 8; color: "#a0101418"; Bildknopf { id: k; anchors.fill: parent; groesse: 16; padding: 6; farbe: "#ffffff" } }
            spacing: 4
            Griff { k.bild: "zurueck"; k.text: "Voriges Bild"; k.onClicked: feld.blaettere(-1) }
            Griff { k.bild: "bild"; k.text: "Groß ansehen"; k.onClicked: Widgets.oeffne(feld.bilder[feld.nr], "") }
            Griff { k.bild: "vor"; k.text: "Nächstes Bild"; k.onClicked: feld.blaettere(1) }
        }
    }
    WidgetTipp {
        kennung: "widget-foto"
        passt: !feld.karte.einstellen && feld.karte.raum === 0 && feld.bilder.length > 0 && feld.karte.o.ordner === ""
        text: "Das sind Bilder aus deinem Ordner „Bilder“. Du kannst auch einen anderen aussuchen."
        knopf: "Ordner wählen"
        onGedrueckt: Widgets.ordnerWaehlen(feld.karte.kennung, "ordner")
    }
    Knopf { visible: feld.karte.einstellen || !!feld.karte.daten.fehler; text: "Ordner mit Bildern wählen"; bild: "ordner"; onClicked: Widgets.ordnerWaehlen(feld.karte.kennung, "ordner") }
    Schrift { visible: feld.karte.einstellen && text !== ""; Layout.fillWidth: true; elide: Text.ElideMiddle; font.pixelSize: 13; color: Thema.neben; text: feld.karte.o.ordner }
}
