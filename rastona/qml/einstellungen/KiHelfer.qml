import QtQuick
import QtQuick.Layouts
import ".."

// Welche KI-Helfer es gibt, welche schon da sind und was noch zu tun ist. „Einrichten“ führt durch den Rest (kiholen.py).
Karte {
    id: karte
    property bool alles: false          // Experten sehen auch die Helfer, die mehr Vorwissen brauchen
    readonly property var alle: JSON.parse(Ki.helferliste)
    readonly property string gewaehlt: Ki.stand.kennung
    readonly property var gezeigt: {
        const da = alle.filter(h => alles || !h.fein || h.installiert || h.id === gewaehlt);
        return da.filter(h => h.installiert).concat(da.filter(h => !h.installiert)).concat(alles || gewaehlt === "eigener" ? [{ id: "eigener", name: "Eigener Helfer", von: "", text: "Startet den Befehl, den du unten einträgst.", konto: "", seite: "", installiert: true, angemeldet: "ja" }] : []);
    }
    titel: "Wer hilft?"
    Column {
        width: parent.width
        Schrift {
            width: parent.width
            padding: 12
            wrapMode: Text.WordWrap
            text: "Klick auf „Einrichten“. Rastona holt den Helfer, wenn du Ja sagst, und führt dich durch die Anmeldung. Danach startest du ihn mit Win + J. Mehr ist nicht zu tun."
        }
        Repeater {
            model: karte.gezeigt
            Item {
                id: zeile
                required property var modelData
                readonly property var h: modelData
                readonly property bool an: karte.gewaehlt === h.id
                readonly property bool bereit: h.installiert && h.angemeldet !== "nein"
                width: karte.width
                height: innen.height + 24
                Rectangle { x: 14; width: parent.width - 28; height: 1; color: Qt.alpha(Thema.text, .08) }
                Rectangle { anchors.fill: parent; anchors.margins: 4; radius: 8; visible: zeile.an; color: Qt.alpha(Thema.akzent, .14) }
                Column {
                    id: innen
                    x: 16; y: 12
                    width: parent.width - 32
                    spacing: 4
                    Row {
                        spacing: 8
                        Schrift { id: name; text: zeile.h.name; font.weight: Font.DemiBold }
                        Rectangle {
                            visible: zeile.h.id !== "eigener"
                            anchors.verticalCenter: name.verticalCenter
                            width: marke.width + 16; height: marke.height + 4; radius: height / 2
                            color: zeile.bereit ? Thema.akzent : Qt.alpha(Thema.text, .12)
                            Schrift {
                                id: marke
                                anchors.centerIn: parent
                                font.pixelSize: 13
                                color: zeile.bereit ? Thema.akzenttext : Thema.text
                                text: !zeile.h.installiert ? "Noch nicht da" : zeile.h.angemeldet === "ja" ? "✓ Bereit" : zeile.h.angemeldet === "nein" ? "Nur noch anmelden" : "✓ Installiert"
                            }
                        }
                    }
                    Schrift { width: parent.width; wrapMode: Text.WordWrap; text: zeile.h.text + (zeile.h.von ? " Von " + zeile.h.von + "." : "") }
                    Schrift { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13; color: Thema.neben; text: zeile.h.konto }
                    Flow {
                        width: parent.width
                        topPadding: 4
                        spacing: 8
                        Knopf { visible: !zeile.h.installiert; text: "Einrichten"; bild: "runterladen"; betont: zeile.an; Accessible.name: zeile.h.name + " einrichten"; onClicked: Ki.richteEin(zeile.h.id) }
                        Knopf { visible: zeile.h.installiert && zeile.h.angemeldet !== "ja"; text: "Anmelden"; betont: zeile.an && !zeile.bereit; Accessible.name: "Bei " + zeile.h.name + " anmelden"; onClicked: Ki.richteEin(zeile.h.id) }
                        Knopf {
                            visible: zeile.h.installiert
                            enabled: !zeile.an
                            text: zeile.an ? "✓ Ausgewählt" : "Auswählen"
                            Accessible.name: zeile.h.name + (zeile.an ? " ist ausgewählt" : " auswählen")
                            onClicked: Ki.waehleHelfer(zeile.h.id)
                        }
                        Knopf { visible: karte.alles && zeile.h.seite !== ""; text: "Webseite"; Accessible.name: "Webseite von " + zeile.h.name; onClicked: Ki.oeffneSeite(zeile.h.seite) }
                    }
                }
            }
        }
    }
}
