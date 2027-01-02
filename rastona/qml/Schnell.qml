import QtQuick
import QtQuick.Layouts

// Netz, Ton, Helligkeit (Win+N)
FocusScope {
    id: feld
    readonly property var s: K.system
    readonly property int breite: 380
    readonly property int hoehe: spalte.implicitHeight + 32
    property string offen: ""       // Netz, für das gerade ein Passwort gefragt ist
    property string meldung: ""
    property bool verbindet: false

    Connections {
        target: K
        function onNetzAntwort(name, antwort) {
            feld.verbindet = false;
            if (antwort === "") {
                feld.offen = "";
                feld.meldung = "";
            } else {
                feld.offen = name;
                feld.meldung = antwort === "passwort" ? "Das Passwort hat nicht gepasst." : "Die Verbindung hat nicht geklappt.";
            }
        }
    }
    function verbinde(name, passwort) {
        meldung = "";
        verbindet = true;
        K.verbinde(name, passwort);
    }
    Component.onCompleted: if (s.wlan && s.wlanan) K.sucheNetze()

    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 16 }
        spacing: 10
        Ueberschrift { text: "Schnell einstellen" }
        RowLayout {
            visible: feld.s.ton >= 0
            spacing: 10
            Bildknopf { bild: feld.s.stumm ? "stumm" : "ton"; text: feld.s.stumm ? "Ton einschalten" : "Ton ausschalten"; onClicked: K.tue("stumm-still") }
            Schieber {
                id: ton
                Layout.fillWidth: true
                focus: true
                to: R.werte["ton.ueber"] ? 150 : 100; stepSize: 5
                Accessible.name: "Lautstärke"
                onMoved: K.setzeTon(value)
                Binding on value { when: !ton.pressed; value: feld.s.ton; restoreMode: Binding.RestoreNone }
            }
            Schrift { Layout.preferredWidth: 30; horizontalAlignment: Text.AlignRight; text: feld.s.stumm ? "aus" : feld.s.ton }
        }
        RowLayout {
            visible: feld.s.hell >= 0
            spacing: 10
            Item { implicitWidth: 36; implicitHeight: 36; Bild { anchors.centerIn: parent; width: 20; height: 20; zeichen: "sonne" } }
            Schieber {
                id: hell
                Layout.fillWidth: true
                from: 5; to: 100; stepSize: 5
                Accessible.name: "Helligkeit"
                onMoved: K.setzeHell(value)
                Binding on value { when: !hell.pressed; value: feld.s.hell; restoreMode: Binding.RestoreNone }
            }
            Schrift { Layout.preferredWidth: 30; horizontalAlignment: Text.AlignRight; text: feld.s.hell }
        }
        RowLayout {
            visible: feld.s.akku >= 0
            spacing: 10
            Item { implicitWidth: 36; implicitHeight: 28; Bild { anchors.centerIn: parent; width: 20; height: 20; zeichen: feld.s.laedt ? "blitz" : "akku" } }
            Schrift { Layout.fillWidth: true; text: "Akku " + feld.s.akku + " %" + (feld.s.akkutext ? ", " + feld.s.akkutext : "") }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.alpha(Thema.text, .18) }
        RowLayout {
            Schrift {
                Layout.fillWidth: true
                font.weight: Font.DemiBold
                text: feld.s.netzart === "kabel" ? "Netz über Kabel" : feld.s.wlan ? "WLAN" : "Kein Netz"
            }
            Umschalter { visible: feld.s.wlan; checked: feld.s.wlanan; onToggled: K.setzeWlan(checked); Accessible.name: "WLAN" }
        }
        Schrift { visible: feld.s.wlan && feld.s.wlanan && feld.s.netze.length === 0; text: feld.s.sucht ? "Suche Netze …" : "Keine Netze gefunden."; color: Thema.neben }
        Repeater {
            model: feld.s.wlanan ? feld.s.netze.slice(0, 7) : []
            ColumnLayout {
                id: netz
                required property var modelData
                spacing: 4
                Zeile {
                    Layout.fillWidth: true
                    text: netz.modelData.name
                    highlighted: netz.modelData.an
                    onClicked: if (!netz.modelData.an) feld.verbinde(netz.modelData.name, "")
                    contentItem: RowLayout {
                        spacing: 10
                        Bild { Layout.preferredWidth: 18; Layout.preferredHeight: 18; zeichen: "wlan"; opacity: .35 + netz.modelData.staerke / 150 }
                        Schrift { Layout.fillWidth: true; text: netz.modelData.name; elide: Text.ElideRight }
                        Schrift { visible: netz.modelData.an; text: "verbunden"; color: Thema.neben; font.pixelSize: 13 }
                        Bild { visible: netz.modelData.sicher; Layout.preferredWidth: 14; Layout.preferredHeight: 14; zeichen: "schloss" }
                    }
                }
                RowLayout {
                    visible: feld.offen === netz.modelData.name
                    Layout.leftMargin: 10
                    Eingabe {
                        id: passwort
                        Layout.fillWidth: true
                        placeholderText: "WLAN-Passwort"
                        echoMode: TextInput.Password
                        onVisibleChanged: if (visible) forceActiveFocus()
                        onAccepted: if (text) feld.verbinde(netz.modelData.name, text)
                    }
                    Knopf { text: "Verbinden"; betont: true; enabled: passwort.text !== "" && !feld.verbindet; onClicked: feld.verbinde(netz.modelData.name, passwort.text) }
                }
            }
        }
        Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; text: feld.verbindet ? "Verbinde …" : feld.meldung }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Knopf { visible: Funk.stand.da; text: "Bluetooth"; bild: "bluetooth"; onClicked: K.tue("einstellungen-bluetooth") }
            Knopf { text: "Bildschirme"; bild: "monitor"; onClicked: K.tue("einstellungen-bildschirm") }
            Knopf { text: Spiel.stand.an ? "Spielmodus ausschalten" : "Spielmodus"; bild: "spielgeraet"; betont: Spiel.stand.an; onClicked: Spiel.setze(!Spiel.stand.an) }
            Knopf { text: "Aufnehmen"; bild: "aufnahme"; onClicked: K.tue("film") }
            Knopf { visible: !Ki.stand.nie; text: "KI: " + Ki.stand.stufenname; bild: "ki"; onClicked: K.zeige("ki") }
            Knopf { text: "Alle Einstellungen"; bild: "zahnrad"; onClicked: K.tue("einstellungen") }
        }
    }
}
