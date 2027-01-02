import QtQuick
import QtQuick.Layouts

// Erklärt das Diktieren, lässt zwischen den Spracherkennungen wählen und lädt beim ersten Mal die gewählte.
FocusScope {
    id: feld
    readonly property int breite: 560
    readonly property int hoehe: spalte.implicitHeight + 36
    readonly property var d: Ideen.diktat
    readonly property var modelle: JSON.parse(Ideen.diktatModelle)
    readonly property var jetzt: modelle.find(m => m.id === d.modell) || null
    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 16 }
        spacing: 12
        Ueberschrift { text: feld.d.lage === "bereit" ? "Diktieren ist bereit" : "Diktieren: sprechen statt tippen" }
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: feld.d.lage === "bereit" ? R.werte["diktat.taste"] === "tippen" ? "Klick in ein Textfeld, drücke Win und H und sprich. Drückst du noch einmal, steht der Text da."
                : "Klick in ein Textfeld, halte Win und H gedrückt und sprich. Lässt du los, steht der Text da."
                : !feld.jetzt ? "Für diesen Rechner gibt es noch keine Spracherkennung."
                : "Dafür lädt Rastona einmal eine Spracherkennung aus dem Internet. Danach geht alles auf diesem Rechner; deine Stimme bleibt hier."
        }
        Schrift {
            visible: feld.modelle.length > 1 && feld.d.lage !== "bereit"
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: "Dein Rechner hat " + Ideen.arbeitsspeicher + " GB Arbeitsspeicher. Dazu passt " + (feld.modelle.find(m => m.empfohlen) || { name: "" }).name + " am besten."
        }
        Repeater {
            model: feld.modelle.length > 1 ? feld.modelle : []
            Zeile {
                id: karte
                required property var modelData
                readonly property bool gewaehlt: modelData.id === feld.d.modell
                Layout.fillWidth: true
                enabled: feld.d.lage === "fehlt" || feld.d.lage === "bereit"
                highlighted: gewaehlt
                text: modelData.name
                Accessible.description: modelData.text
                Accessible.checked: gewaehlt
                onClicked: Ideen.diktatNimm(modelData.id)
                contentItem: RowLayout {
                    spacing: 10
                    ColumnLayout {
                        spacing: 4
                        Schrift { Layout.fillWidth: true; font.weight: Font.DemiBold; text: karte.modelData.name + (karte.modelData.empfohlen ? "  ·  empfohlen" : "") }
                        Schrift { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: karte.modelData.text }
                        Schrift {
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            font.pixelSize: 13
                            color: Thema.neben
                            text: (karte.modelData.da ? "Schon geladen" : karte.modelData.mb + " MB zum Laden") + ", beim Diktieren etwa " + (karte.modelData.ram / 1000).toLocaleString(Qt.locale("de_DE"), "f", 1) + " GB Arbeitsspeicher"
                        }
                    }
                    Bild { opacity: karte.gewaehlt ? 1 : 0; Layout.preferredWidth: 18; Layout.preferredHeight: 18; zeichen: "haken" }
                }
            }
        }
        Fortschritt { visible: feld.d.lage === "laedt"; Layout.fillWidth: true; to: 100; value: feld.d.prozent }
        Schrift { visible: feld.d.fehler !== ""; Layout.fillWidth: true; wrapMode: Text.WordWrap; text: feld.d.fehler }
        RowLayout {
            spacing: 8
            Knopf {
                focus: true
                visible: feld.d.lage === "fehlt" && feld.jetzt !== null
                betont: true
                text: feld.d.fehler ? "Noch einmal versuchen" : feld.jetzt ? feld.jetzt.name + " laden (" + feld.jetzt.mb + " MB)" : ""
                onClicked: Ideen.diktatLaden()
            }
            Schrift { visible: feld.d.lage === "laedt"; text: feld.d.prozent + " % geladen. Du kannst weiterarbeiten." }
            Knopf { visible: feld.d.lage !== "laedt"; text: feld.d.lage === "bereit" ? "Gut" : "Später"; onClicked: K.klappe_zu() }
            Item { Layout.fillWidth: true }
            Knopf { visible: feld.d.lage === "fehlt"; text: "Brauche ich nicht"; onClicked: Ideen.diktatAus() }
        }
    }
}
