import QtQuick
import ".."

// Ein Passwort aus Bausteinen zusammensetzen und zusehen, wie es stärker wird. Getippt wird nichts, damit niemand sein echtes Passwort eingibt.
// Angaben in „mit“: woerter, zahlen, zeichen (Listen von Texten).
Uebung {
    id: feld
    property int fehler: 0
    readonly property int aufgaben: 1
    property var teile: []                  // [{ text, art }] in der gewählten Reihenfolge
    readonly property string wort: teile.map(t => t.text).join("")
    readonly property int woerter: teile.filter(t => t.art === "wort").length
    readonly property var ziele: [
        { text: "Mindestens 12 Zeichen lang", da: wort.length >= 12 },
        { text: "Mindestens drei Wörter", da: woerter >= 3 },
        { text: "Eine Zahl ist dabei", da: teile.some(t => t.art === "zahl") },
        { text: "Ein Zeichen wie ! oder ? ist dabei", da: teile.some(t => t.art === "zeichen") }
    ]
    readonly property int staerke: ziele.filter(z => z.da).length
    readonly property var stufen: ["Noch leer", "Schwach", "Geht so", "Schon gut", "Stark!"]
    readonly property var farben: ["#9aa5ad", "#d8452f", "#f2a134", "#c9b621", "#4aa96c"]
    fertig: staerke === ziele.length
    hinweis: fertig ? "So ein Passwort ist stark und leicht zu merken. Nimm für dein echtes aber eigene Wörter." : wort.length > 40 ? "Das reicht, länger muss es nicht sein." : ""

    function dazu(text, art) { if (wort.length <= 40) teile = [...teile, { text: text, art: art }]; }

    Rollfeld {
        id: rolle
        anchors.fill: parent
        Column {
            width: rolle.width - 12
            spacing: 12

            // Das Passwort, wie es gerade aussieht
            Rectangle {
                width: parent.width
                height: Math.max(64, anzeige.height + 28)
                radius: 10
                color: Qt.alpha(Thema.text, .06)
                border.width: 2
                border.color: feld.farben[feld.wort === "" ? 0 : Math.max(1, feld.staerke)]
                Accessible.role: Accessible.StaticText
                Accessible.name: feld.wort === "" ? "Das Passwort ist noch leer" : "Dein Übungspasswort: " + feld.wort
                Bild { x: 16; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; zeichen: feld.fertig ? "schloss" : "schlossauf"; farbe: parent.border.color }
                Satz {
                    id: anzeige
                    x: 58; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 74
                    px: 24
                    font.family: "monospace"
                    wrapMode: Text.WrapAnywhere
                    color: feld.wort === "" ? Thema.neben : Thema.text
                    text: feld.wort === "" ? "Klick unten auf die Bausteine" : feld.wort
                }
            }

            // Wie stark ist es?
            Row {
                width: parent.width
                spacing: 12
                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 4
                    Repeater {
                        model: feld.ziele.length
                        Rectangle {
                            required property int index
                            width: 44; height: 12; radius: 6
                            color: feld.wort !== "" && index < Math.max(1, feld.staerke) ? feld.farben[Math.max(1, feld.staerke)] : Qt.alpha(Thema.text, .15)
                        }
                    }
                }
                Satz { anchors.verticalCenter: parent.verticalCenter; px: 18; font.weight: Font.Bold; text: feld.stufen[feld.wort === "" ? 0 : Math.max(1, feld.staerke)] }
            }
            Grid {
                width: parent.width
                columns: width > 620 ? 2 : 1
                columnSpacing: 18
                rowSpacing: 4
                Repeater {
                    model: feld.ziele
                    Row {
                        required property var modelData
                        width: (parent.width - (parent.columns - 1) * 18) / parent.columns
                        spacing: 8
                        Accessible.role: Accessible.StaticText
                        Accessible.name: modelData.text + (modelData.da ? ": erfüllt" : ": fehlt noch")
                        Rectangle {
                            y: 2; width: 22; height: 22; radius: 11
                            color: modelData.da ? "#4aa96c" : "transparent"
                            border.width: 2
                            border.color: modelData.da ? "#4aa96c" : Qt.alpha(Thema.text, .4)
                            Bild { visible: modelData.da; anchors.centerIn: parent; width: 14; height: 14; zeichen: "haken"; farbe: "#ffffff"; strich: 2.6 }
                        }
                        Satz { width: parent.width - 30; px: 17; text: modelData.text }
                    }
                }
            }

            Satz { px: 16; font.weight: Font.Bold; color: Thema.neben; text: "Wörter" }
            Flow {
                width: parent.width
                spacing: 8
                Repeater { id: wortsteine; model: feld.mit.woerter || []; Taster { required property string modelData; text: modelData; px: 18; padding: 9; onClicked: feld.dazu(modelData, "wort") } }
            }
            Satz { px: 16; font.weight: Font.Bold; color: Thema.neben; text: "Zahlen und Zeichen" }
            Flow {
                width: parent.width
                spacing: 8
                Repeater { model: feld.mit.zahlen || []; Taster { required property string modelData; text: modelData; px: 18; padding: 9; Accessible.name: "Zahl " + modelData; onClicked: feld.dazu(modelData, "zahl") } }
                Repeater { model: feld.mit.zeichen || []; Taster { required property string modelData; text: modelData; px: 18; padding: 9; Accessible.name: "Zeichen " + modelData; onClicked: feld.dazu(modelData, "zeichen") } }
            }
            Row {
                spacing: 10
                Taster { bild: "widerruf"; text: "Letzten Baustein weg"; px: 16; padding: 9; enabled: feld.teile.length > 0; opacity: enabled ? 1 : .5; onClicked: feld.teile = feld.teile.slice(0, -1) }
                Taster { bild: "neustart"; text: "Neu anfangen"; px: 16; padding: 9; enabled: feld.teile.length > 0; opacity: enabled ? 1 : .5; onClicked: feld.teile = [] }
            }
            Item { width: 1; height: 4 }
        }
    }
    Timer { interval: 80; running: true; onTriggered: if (wortsteine.count && wortsteine.itemAt(0)) wortsteine.itemAt(0).forceActiveFocus() }
    Mehrunten { ziel: rolle }
}
