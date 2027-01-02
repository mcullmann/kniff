import QtQuick
import QtQuick.Layouts

// Wie voll Maus, Tastatur, Kopfhörer und anderes Zubehör noch sind; Fastleeres steht oben.
ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Akkus"
    readonly property color warnung: Thema.grund.hslLightness < .5 ? "#ff8f6b" : "#c2410c"
    readonly property var rechner: K.system
    readonly property var geraete: (karte.o.eigener && rechner.akku >= 0 ? [{ id: "rechner", name: "Dieser Rechner", zeichen: "laptop", bekannt: true, prozent: rechner.akku, text: rechner.akku + " %", laedt: rechner.laedt, voll: false, niedrig: !rechner.laedt && rechner.akku <= R.werte["strom.zubehoer_ab"] }] : []).concat(Zubehoer.liste)
    readonly property var liste: karte.o.nurniedrig ? geraete.filter(z => z.niedrig) : geraete
    spacing: 10
    Schrift {
        visible: feld.liste.length === 0
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Thema.neben
        text: feld.geraete.length ? "Alles gut geladen." : "Schalte deine kabellose Maus, Tastatur oder Kopfhörer ein. Sie erscheinen hier von selbst. Manche Geräte verraten ihren Akkustand nicht."
    }
    Repeater {
        model: feld.liste
        RowLayout {
            id: zeile
            required property var modelData
            Layout.fillWidth: true
            spacing: 10
            Accessible.role: Accessible.StaticText
            Accessible.name: modelData.name + ": " + stand.text
            Bild { Layout.preferredWidth: 22; Layout.preferredHeight: 22; zeichen: zeile.modelData.zeichen; farbe: zeile.modelData.niedrig ? feld.warnung : Thema.text }
            ColumnLayout {
                spacing: 4
                RowLayout {
                    Schrift { Layout.fillWidth: true; text: zeile.modelData.name; elide: Text.ElideRight; textFormat: Text.PlainText }
                    Schrift { id: stand; text: zeile.modelData.text + (zeile.modelData.laedt && zeile.modelData.bekannt ? ", lädt" : ""); font.pixelSize: 13; font.weight: zeile.modelData.niedrig ? Font.DemiBold : Font.Normal; color: zeile.modelData.niedrig ? feld.warnung : Thema.neben }
                }
                Rectangle {
                    visible: zeile.modelData.bekannt
                    Layout.fillWidth: true
                    implicitHeight: 6; radius: 3
                    color: Qt.alpha(Thema.text, .15)
                    Rectangle { height: 6; radius: 3; width: Math.max(6, parent.width * zeile.modelData.prozent / 100); color: zeile.modelData.niedrig ? feld.warnung : Thema.akzent }
                }
            }
        }
    }
    Schrift {
        visible: Zubehoer.stumm !== "" && !karte.o.nurniedrig
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
        color: Thema.neben
        font.pixelSize: 13
        text: "Die Tastatur am Funkstecker „" + Zubehoer.stumm + "“ verrät ihren Akkustand nur über Bluetooth."
    }
}
