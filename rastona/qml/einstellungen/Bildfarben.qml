import QtQuick
import ".."

// Farben vom Hintergrundbild. Ein Punkt zeigt jede Farbe, die Rastona im Bild gefunden hat; ein Klick wählt sie.
Karte {
    id: karte
    titel: "Farben vom Bild nehmen?"
    readonly property string jetzt: R.werte["grund.farben"]
    readonly property var toene: K.bildtoene
    readonly property int wahl: R.werte["grund.farbwahl"]
    readonly property int gilt: wahl > 0 && wahl <= toene.length ? wahl : 1
    Column {
        width: parent.width
        padding: 12
        topPadding: 6
        spacing: 12
        Flow {
            width: parent.width - 28
            spacing: 8
            Repeater {
                model: [["aus", "Nein, wie im Skin", "zu"], ["akzent", "Nur Knöpfe", "tipp"], ["alles", "Ja, alles", "bild"]]
                Knopf {
                    required property var modelData
                    text: modelData[1]
                    bild: modelData[2]
                    betont: karte.jetzt === modelData[0]
                    Accessible.checked: betont
                    onClicked: R.setze("grund.farben", modelData[0])
                }
            }
        }
        Row {
            visible: karte.jetzt !== "aus" && karte.toene.length > 0
            spacing: 10
            Repeater {
                model: karte.toene
                Rectangle {
                    id: punkt
                    required property var modelData
                    required property int index
                    readonly property bool an: index + 1 === karte.gilt
                    width: 36; height: 36; radius: 18
                    color: "transparent"
                    border { width: an || activeFocus ? 3 : 0; color: activeFocus ? Thema.text : Thema.akzent }
                    activeFocusOnTab: true
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: "Farbe " + (index + 1) + " aus dem Bild"
                    Accessible.checked: an
                    function nimm() { R.setze("grund.farbwahl", index + 1); }
                    Keys.onReturnPressed: nimm()
                    Keys.onSpacePressed: nimm()
                    Rectangle { anchors.centerIn: parent; width: 26; height: 26; radius: 13; color: punkt.modelData; border { width: 1; color: Qt.alpha(Thema.text, .35) } }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: punkt.nimm() }
                }
            }
        }
        Schrift {
            width: parent.width - 28
            wrapMode: Text.WordWrap
            color: Thema.neben
            font.pixelSize: 13
            text: karte.jetzt === "aus" ? "Leiste, Knöpfe und Fenster bekommen dann Farben, die zu deinem Bild passen."
                : karte.toene.length > 1 ? "Klick auf die Farbe, die dir am besten gefällt. Ein neues Bild bringt neue Farben mit."
                : karte.toene.length ? "Diese Farbe hat Rastona in deinem Bild gefunden. Ein neues Bild bringt neue Farben mit."
                : K.skin.werte.hintergrund === (K.skin.basis || K.skin.id) ? "Das Bild vom Skin passt schon zu seinen Farben. Wähle oben ein anderes oder dein eigenes."
                : "In diesem Bild ist fast keine Farbe. Darum gelten die Farben vom Skin."
        }
    }
}
