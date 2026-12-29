import QtQuick
import QtQuick.Layouts
import ".."

// WLAN: Netze in der Nähe, mit Passwortfeld gleich in der Zeile.
Karte {
    id: feld
    readonly property var s: K.system
    property string offen: ""
    property string meldung: ""
    property bool verbindet: false
    titel: "WLAN"
    readonly property bool zeigen: s.wlan
    Component.onCompleted: if (s.wlan && s.wlanan) K.sucheNetze()
    Connections {
        target: K
        function onNetzAntwort(name, antwort) {
            feld.verbindet = false;
            feld.offen = antwort === "" ? "" : name;
            feld.meldung = antwort === "" ? "" : antwort === "passwort" ? "Dieses Netz braucht das richtige Passwort." : "Die Verbindung hat nicht geklappt.";
        }
    }
    function verbinde(name, passwort) { meldung = ""; verbindet = true; offen = name; K.verbinde(name, passwort); }
    Stellzeile { width: parent.width; z_: ({ name: "WLAN", hilfe: feld.s.netzart === "wlan" ? "Verbunden mit " + feld.s.netz : "", art: "schalter", bild: "wlan" }); wert: feld.s.wlanan; onGeaendert: neu => K.setzeWlan(neu) }
    Repeater {
        model: feld.s.wlanan ? feld.s.netze : []
        Column {
            id: netz
            required property var modelData
            readonly property bool hier: feld.offen === modelData.name
            width: parent.width
            Zeile {
                width: parent.width
                height: 44
                leftPadding: 16; rightPadding: 16
                text: netz.modelData.name
                highlighted: netz.modelData.an
                onClicked: if (!netz.modelData.an) feld.verbinde(netz.modelData.name, "")
                contentItem: RowLayout {
                    spacing: 14
                    Bild { Layout.preferredWidth: 20; Layout.preferredHeight: 20; zeichen: "wlan"; opacity: .35 + netz.modelData.staerke / 150 }
                    Schrift { Layout.fillWidth: true; text: netz.modelData.name; elide: Text.ElideRight }
                    Schrift { text: netz.modelData.an ? "verbunden" : netz.hier && feld.verbindet ? "Verbinde …" : netz.hier ? feld.meldung : ""; color: Thema.neben; font.pixelSize: 12 }
                    Bild { visible: netz.modelData.sicher; Layout.preferredWidth: 15; Layout.preferredHeight: 15; zeichen: "schloss" }
                }
            }
            RowLayout {
                visible: netz.hier && feld.meldung !== ""
                x: 48; width: parent.width - 64; height: visible ? 48 : 0
                Eingabe { id: wort; Layout.fillWidth: true; placeholderText: "WLAN-Passwort"; echoMode: TextInput.Password; onVisibleChanged: if (visible) forceActiveFocus(); onAccepted: if (text) feld.verbinde(netz.modelData.name, text) }
                Knopf { text: "Verbinden"; betont: true; enabled: wort.text !== "" && !feld.verbindet; onClicked: feld.verbinde(netz.modelData.name, wort.text) }
            }
        }
    }
    Schrift { visible: feld.s.wlanan && feld.s.netze.length === 0; padding: 16; text: feld.s.sucht ? "Suche Netze …" : "Keine Netze gefunden."; color: Thema.neben }
}
