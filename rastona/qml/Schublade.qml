import QtQuick
import QtQuick.Layouts

// Was soll die Schublade zeigen? Das Fenster von eben oder ein Programm.
FocusScope {
    id: feld
    readonly property int breite: 560
    readonly property int hoehe: 440
    readonly property var stand: Ideen.schubladenwahl()
    readonly property var zeilen: {
        const oben = [];
        if (eingabe.text === "" && stand.fenster) oben.push({ name: "Dieses Fenster: " + stand.fenster, was: "fenster", zeichen: "fenster" });
        if (eingabe.text === "" && stand.drin) oben.push({ name: "Schublade leeren: " + stand.drin, was: "leer", zeichen: "zu" });
        const ps = eingabe.text === "" ? K.alleProgramme : K.suche(eingabe.text);
        return oben.concat(ps.map(p => ({ name: p.name, was: p.id, symbol: p.bild })));
    }
    function nimm(i) { if (zeilen[i]) Ideen.schubladeFuellen(zeilen[i].was); }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 8
        Ueberschrift { text: "Was soll in die Schublade?" }
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            opacity: .8
            text: "Win und ^ holt es von oben herein und schiebt es wieder weg. Gut für Musik oder Notizen."
        }
        Eingabe {
            id: eingabe
            Layout.fillWidth: true
            focus: true
            placeholderText: "Programm suchen"
            Accessible.name: "Programm suchen"
            onTextChanged: liste.currentIndex = 0
            Keys.onDownPressed: liste.incrementCurrentIndex()
            Keys.onUpPressed: liste.decrementCurrentIndex()
            onAccepted: feld.nimm(liste.currentIndex)
        }
        Rollfeld {
            Layout.fillWidth: true
            Layout.fillHeight: true
            ListView {
                id: liste
                model: feld.zeilen
                clip: true
                delegate: Zeile {
                    id: zeile
                    required property var modelData
                    required property int index
                    width: liste.width - 12
                    highlighted: liste.currentIndex === index
                    Accessible.name: modelData.name
                    onClicked: feld.nimm(index)
                    contentItem: RowLayout {
                        spacing: 10
                        Bild { Layout.preferredWidth: 22; Layout.preferredHeight: 22; zeichen: zeile.modelData.zeichen || ""; symbol: zeile.modelData.symbol || "" }
                        Schrift { Layout.fillWidth: true; text: zeile.modelData.name; textFormat: Text.PlainText; elide: Text.ElideRight }
                    }
                }
            }
        }
    }
}
