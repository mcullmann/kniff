import QtQuick
import ".."

// Die drei Knöpfe am Fenster, groß gezeichnet und in der Reihenfolge, in der sie gerade wirklich stehen.
Blatt {
    id: feld
    readonly property var knoepfe: {
        const a = [{ art: "klein", name: "Weglegen", text: "Der Strich legt das Fenster in die Leiste. Es ist nicht weg: Ein Klick auf sein Bild in der Leiste holt es zurück." },
                   { art: "gross", name: "Groß machen", text: "Das Viereck macht das Fenster so groß wie den Bildschirm. Noch ein Klick macht es wieder klein." },
                   { art: "zu", name: "Schließen", text: "Das Kreuz schließt das Fenster. Du bist dann mit diesem Programm fertig." }];
        return Anfang.ecke === "links" ? [a[2], a[0], a[1]] : a;
    }
    Column {
        width: feld.width - 12
        spacing: 12
        Repeater {
            model: feld.knoepfe
            Flaeche {
                id: karte
                required property var modelData
                width: parent.width
                height: Math.max(96, worte.height + 30)
                Rectangle {
                    id: knopf
                    x: 20; anchors.verticalCenter: parent.verticalCenter
                    width: 64; height: 64; radius: 10
                    readonly property color strich: Thema.text
                    color: Qt.alpha(Thema.text, .10)
                    Rectangle { visible: karte.modelData.art === "klein"; anchors.centerIn: parent; width: 26; height: 3; color: knopf.strich }
                    Rectangle { visible: karte.modelData.art === "gross"; anchors.centerIn: parent; width: 25; height: 25; color: "transparent"; border.width: 3; border.color: knopf.strich }
                    Bild { visible: karte.modelData.art === "zu"; anchors.centerIn: parent; width: 42; height: 42; zeichen: "zu"; strich: 2 }
                }
                Column {
                    id: worte
                    x: 106; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - x - 20
                    spacing: 4
                    Satz { width: parent.width; text: karte.modelData.name; px: 20; font.weight: Font.Bold }
                    Satz { width: parent.width; text: karte.modelData.text; px: 17 }
                }
            }
        }
    }
}
