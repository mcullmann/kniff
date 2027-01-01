import QtQuick
import QtQuick.Layouts

// Was man zum Rechner sagen kann
GridLayout {
    columns: 2
    columnSpacing: 16
    rowSpacing: 6
    Repeater {
        model: [["„Öffne Firefox“", "Programme, Ordner und Dateien öffnen"], ["„Klick auf Speichern“", "Knöpfe und Schrift anklicken"], ["„Zeig Nummern“", "Alles bekommt eine Nummer, dann: „Drei“"],
                ["„Schreibe Hallo Oma“", "Text eintippen"], ["„Fenster nach links“", "Fenster ordnen und schließen"], ["„Runter“, „Lauter“, „Kopieren“", "Blättern, Ton, Tasten"], ["„Was steht hier?“", "Die KI erklärt den Text. Dafür muss sie an sein."]]
            .reduce((l, z) => l.concat(z), [])
        Schrift {
            required property string modelData
            required property int index
            Layout.fillWidth: index % 2 === 1
            Layout.alignment: Qt.AlignTop
            wrapMode: Text.WordWrap
            font.weight: index % 2 ? Font.Normal : Font.DemiBold
            color: index % 2 ? Thema.neben : Thema.text
            text: modelData
        }
    }
}
