import QtQuick
import QtQuick.Layouts
import ".."

// Überblick: das Wichtigste als große Karten. Wer mehr will, nimmt die Liste links oder die Suche.
Column {
    id: seite
    spacing: 20
    readonly property var sys: K.system
    readonly property var karten: [
        { ziel: "netz", bild: "wlan", name: "Internet", text: sys.netz ? "Verbunden mit " + sys.netz : sys.netzart === "kabel" ? "Mit Kabel verbunden" : "Nicht verbunden" },
        { ziel: "bluetooth", bild: "bluetooth", name: "Bluetooth", text: "Kopfhörer, Maus, Handy" },
        { ziel: "ton", bild: "ton", name: "Ton", text: sys.stumm ? "Stumm" : sys.ton >= 0 ? "Lautstärke " + sys.ton + " %" : "Lautsprecher und Mikrofon" },
        { ziel: "bildschirm", bild: "monitor", name: "Bildschirme", text: Schirme.liste.length > 1 ? Schirme.liste.length + " Bildschirme" : "Größe und Helligkeit" },
        { ziel: "hintergrund", bild: "bild", name: "Hintergrundbild", text: "Such dir ein Bild aus" },
        { ziel: "aussehen", bild: "pinsel", name: "Aussehen", text: "Skin: " + K.skin.name },
        { ziel: "drucker", bild: "drucker", name: "Drucker", text: "Hinzufügen und auswählen" },
        { ziel: "updates", bild: "paket", name: "Programme", text: "Installieren und aktualisieren" },
        { ziel: "hilfe", bild: "auge", name: "Leichter bedienen", text: "Größer, ruhiger, mit weniger Tasten" }
    ]
    Grid {
        id: gitter
        width: parent.width
        columns: width < 520 ? 1 : width < 720 ? 2 : 3
        spacing: 12
        Repeater {
            model: seite.karten
            Rectangle {
                id: karte
                required property var modelData
                width: (gitter.width - (gitter.columns - 1) * gitter.spacing) / gitter.columns
                height: 92
                radius: Math.max(10, Thema.ecke)
                color: Qt.alpha(Thema.text, zeiger.pressed ? .14 : zeiger.containsMouse ? .1 : .055)
                border.width: activeFocus ? 2 : 1
                border.color: activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .07)
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: modelData.name + ", " + modelData.text
                Accessible.onPressAction: oeffne()
                function oeffne() { R.gehezu(modelData.ziel, ""); }
                Keys.onReturnPressed: oeffne()
                Keys.onSpacePressed: oeffne()
                Rectangle {
                    x: 16; anchors.verticalCenter: parent.verticalCenter
                    width: 46; height: 46; radius: 23
                    color: Qt.alpha(Thema.akzent, .22)
                    Bild { anchors.centerIn: parent; width: 23; height: 23; zeichen: karte.modelData.bild }
                }
                Column {
                    x: 76; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - x - 12
                    spacing: 3
                    Schrift { width: parent.width; text: karte.modelData.name; font.pixelSize: 16; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12; font.weight: Font.DemiBold; elide: Text.ElideRight }
                    Schrift { width: parent.width; text: karte.modelData.text; textFormat: Text.PlainText; color: Thema.neben; font.pixelSize: 12; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                }
                MouseArea { id: zeiger; anchors.fill: parent; hoverEnabled: true; onClicked: karte.oeffne() }
            }
        }
    }
    Karte {
        width: parent.width
        visible: Werk.geaendert.length > 0
        titel: "Von dir geändert"
        Repeater {
            model: Werk.geaendert
            Item {
                id: zeile
                required property var modelData
                required property int index
                width: parent.width
                height: 50
                Rectangle { visible: zeile.index > 0; x: 14; width: parent.width - 28; height: 1; color: Qt.alpha(Thema.text, .08) }
                RowLayout {
                    anchors { fill: parent; leftMargin: 16; rightMargin: 10 }
                    spacing: 12
                    Bild { Layout.preferredWidth: 20; Layout.preferredHeight: 20; zeichen: zeile.modelData.bild }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Schrift { Layout.fillWidth: true; text: zeile.modelData.name; elide: Text.ElideRight }
                        Schrift { Layout.fillWidth: true; text: zeile.modelData.bereich; color: Thema.neben; font.pixelSize: 12 }
                    }
                    Schrift { Layout.maximumWidth: parent.width * .35; text: zeile.modelData.wert; textFormat: Text.PlainText; color: Thema.neben; elide: Text.ElideRight }
                    Bildknopf { bild: "vor"; groesse: 15; text: "Zur Einstellung"; onClicked: R.gehezu(zeile.modelData.seite, zeile.modelData.id) }
                    Bildknopf { bild: "widerruf"; groesse: 15; text: "Zurück zur Vorgabe"; onClicked: R.zuruecksetzen(zeile.modelData.id) }
                }
            }
        }
    }
}
