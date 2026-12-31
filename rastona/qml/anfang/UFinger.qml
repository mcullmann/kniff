import QtQuick
import ".."

// Tippen mit zehn Fingern: Die Farbe der Taste sagt, welcher Finger dran ist. Ein falscher Buchstabe zählt einfach nicht. Keine Zeit, keine Wertung.
Uebung {
    id: feld
    readonly property string wort: mit.wort || ""
    property int gut: 0
    property bool falsch: false
    readonly property string naechste: wort[gut] || ""
    readonly property int finger: naechste === " " ? 8 : brett.fingerVon(brett.aufschrift(naechste))
    readonly property var namen: ["linker kleiner Finger", "linker Ringfinger", "linker Mittelfinger", "linker Zeigefinger", "rechter Zeigefinger", "rechter Mittelfinger", "rechter Ringfinger", "rechter kleiner Finger", "Daumen"]
    fertig: wort !== "" && gut === wort.length
    hinweis: fertig ? "" : !tasten.activeFocus ? "Klick auf den Text, dann kannst du schreiben." : falsch ? "Das war eine andere Taste. Such die Farbe: " + namen[finger] + "." : "Dran ist: " + namen[finger]
    Component.onCompleted: tasten.forceActiveFocus()
    Item {
        id: tasten
        focus: true
        Accessible.role: Accessible.EditableText
        Accessible.name: "Schreib: " + feld.wort.slice(feld.gut)
        Keys.onPressed: e => {
            if (feld.fertig || e.text === "" || e.text < " " || e.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)) return;
            e.accepted = true;
            if (e.text === feld.naechste) { feld.gut++; feld.falsch = false; } else { feld.falsch = true; wackeln.restart(); }
        }
    }
    Flaeche {
        id: oben
        width: parent.width; height: 78
        color: Thema.feld
        border.width: tasten.activeFocus ? 3 : 1
        border.color: feld.fertig ? "#4aa96c" : tasten.activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .3)
        MouseArea { anchors.fill: parent; onClicked: tasten.forceActiveFocus() }
        Row {
            id: zeile
            anchors.verticalCenter: parent.verticalCenter
            property real aus: 0
            x: (parent.width - width) / 2 + aus
            SequentialAnimation { id: wackeln; NumberAnimation { target: zeile; property: "aus"; to: 7; duration: 45 } NumberAnimation { target: zeile; property: "aus"; to: -7; duration: 70 } NumberAnimation { target: zeile; property: "aus"; to: 0; duration: 45 } }
            Repeater {
                model: feld.wort.length
                Rectangle {
                    required property int index
                    readonly property bool jetzt: index === feld.gut
                    width: Math.min(38, (oben.width - 40) / feld.wort.length); height: 52; radius: 6
                    color: jetzt ? brett.farben[feld.finger] : "transparent"
                    Satz { anchors.centerIn: parent; px: 29; font.weight: Font.Bold; color: parent.jetzt ? "#1c1c22" : parent.index < feld.gut ? "#4aa96c" : Thema.text; text: feld.wort[parent.index] === " " ? "␣" : feld.wort[parent.index]; opacity: feld.wort[parent.index] === " " && !parent.jetzt ? .4 : 1 }
                }
            }
        }
    }
    readonly property bool haende: height > 330
    Tastenbild {
        id: brett
        anchors { top: oben.bottom; topMargin: 12; horizontalCenter: parent.horizontalCenter }
        width: Math.min(parent.width, einheit * 15.2 + 40)
        einheit: Math.max(16, Math.min((feld.width - 24) / 15.2, (feld.height - oben.height - 36 - (feld.haende ? 108 : 0)) / 5, 46))
        bunt: true
        an: feld.fertig ? [] : feld.naechste === " " ? ["Leertaste"] : [brett.aufschrift(feld.naechste)]
    }
    // Zwei Hände, der richtige Finger leuchtet
    Row {
        visible: feld.haende
        anchors { top: brett.bottom; topMargin: 10; horizontalCenter: parent.horizontalCenter }
        spacing: 70
        Repeater {
            model: 2
            Row {
                id: hand
                required property int index
                spacing: 5
                Repeater {
                    model: 5
                    Rectangle {
                        required property int index
                        readonly property int nr: hand.index ? (index === 0 ? 8 : index + 3) : (index === 4 ? 8 : index)
                        readonly property bool jetzt: !feld.fertig && nr === feld.finger
                        width: 28; radius: 14
                        height: nr === 8 ? 48 : [62, 80, 90, 78, 78, 90, 80, 62][nr]
                        y: 92 - height
                        color: jetzt ? brett.farben[nr] : Qt.alpha(brett.farben[nr], .28)
                        border.width: jetzt ? 3 : 0
                        border.color: Thema.text
                    }
                }
            }
        }
    }
}
