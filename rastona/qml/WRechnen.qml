import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Taschenrechner"
    readonly property var antwort: Widgets.rechne(aufgabe.text, karte.o.stellen, karte.o.basis)
    spacing: 6
    // Nach = steht das Ergebnis in der Zeile, und es geht damit weiter.
    function fertig() { if (antwort.wert !== "") { aufgabe.text = antwort.wert.replace(/\.(?=\d{3})/g, ""); aufgabe.cursorPosition = aufgabe.length; } }
    function tippe(t) {
        if (t === "=") fertig();
        else if (t === "C") aufgabe.clear();
        else if (t === "⌫") aufgabe.remove(aufgabe.cursorPosition - 1, aufgabe.cursorPosition);
        else aufgabe.insert(aufgabe.cursorPosition, t);
    }
    Eingabe { id: aufgabe; Layout.fillWidth: true; font.pixelSize: 18; horizontalAlignment: Text.AlignRight; placeholderText: "12 + 30"; Accessible.name: "Aufgabe"; onAccepted: feld.fertig() }
    Schrift {
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignRight
        elide: Text.ElideLeft
        font.pixelSize: feld.antwort.wert !== "" ? 24 : 14
        font.weight: feld.antwort.wert !== "" ? Font.DemiBold : Font.Normal
        color: feld.antwort.wert !== "" ? Thema.text : Thema.neben
        text: feld.antwort.wert !== "" ? "= " + feld.antwort.wert : /[\d)]\s*$/.test(aufgabe.text) ? feld.antwort.fehler : " "
    }
    Schrift { visible: text !== ""; Layout.fillWidth: true; horizontalAlignment: Text.AlignRight; font.pixelSize: 12; font.family: "monospace"; color: Thema.neben; text: feld.antwort.basis }
    GridLayout {
        visible: feld.karte.o.tasten
        columns: 4
        rowSpacing: 5
        columnSpacing: 5
        Repeater {
            model: ["C", "(", ")", "÷", "7", "8", "9", "×", "4", "5", "6", "−", "1", "2", "3", "+", "0", ",", "⌫", "="]
            Knopf {
                required property string modelData
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                text: modelData
                betont: modelData === "="
                focusPolicy: Qt.TabFocus
                contentItem: Schrift { text: parent.text; color: parent.schrift; font.pixelSize: 16; horizontalAlignment: Text.AlignHCenter }
                Accessible.name: ({ "C": "Alles löschen", "⌫": "Letztes Zeichen löschen", "÷": "geteilt durch", "×": "mal", "−": "minus" })[modelData] || modelData
                onClicked: feld.tippe(modelData)
            }
        }
    }
}
