import QtQuick
import ".."
import "../anfang"

// Die allererste Frage. Wer noch nie eine Maus in der Hand hatte, erfährt hier gleich, wie man antwortet.
Rollfeld {
    id: feld
    signal neu()
    signal kenner()
    function waehle() { zweite.forceActiveFocus(); }
    Column {
        width: feld.width - 12
        spacing: 14
        Flaeche {
            width: parent.width
            height: Math.max(maus.height, wie.implicitHeight) + 28
            Mausbild { id: maus; x: 24; anchors.verticalCenter: parent.verticalCenter; width: 72; height: 110; teil: "links" }
            Satz {
                id: wie
                x: 122; anchors.verticalCenter: parent.verticalCenter
                width: parent.width - x - 20
                text: "So antwortest du: Schieb die Maus über den Tisch, bis der kleine Pfeil auf einem der beiden Felder steht. Drück dann einmal kurz die linke Maustaste."
            }
        }
        Repeater {
            model: [{ neu: true, bild: "stern", titel: Anfang.angefangen ? "Weiter mit den ersten Schritten" : "Nein, das ist neu für mich", text: Anfang.angefangen ? "Du machst dort weiter, wo du aufgehört hast." : "Ich zeige dir alles von Anfang an. Du kannst jederzeit eine Pause machen." },
                    { neu: false, bild: "haken", titel: "Ja, ich kenne mich aus", text: "Dann richten wir nur kurz alles ein." }]
            Rectangle {
                id: karte
                required property var modelData
                required property int index
                Component.onCompleted: if (index === 1) feld.zweite = karte
                function nimm() { if (modelData.neu) feld.neu(); else feld.kenner(); }
                width: parent.width
                height: worte.height + 40
                radius: Math.max(10, Thema.ecke)
                color: Qt.alpha(Thema.akzent, griff.containsMouse ? .34 : .16)
                border.width: activeFocus ? 3 : 1
                border.color: Thema.akzent
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: modelData.titel
                Accessible.onPressAction: nimm()
                Keys.onReturnPressed: nimm()
                Keys.onEnterPressed: nimm()
                Keys.onSpacePressed: nimm()
                Bild { x: 24; anchors.verticalCenter: parent.verticalCenter; width: 40; height: 40; zeichen: karte.modelData.bild; farbe: Thema.akzent }
                Column {
                    id: worte
                    x: 88; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - x - 20
                    spacing: 4
                    Satz { width: parent.width; px: 22; font.weight: Font.Bold; text: karte.modelData.titel }
                    Satz { width: parent.width; px: 17; color: Thema.neben; text: karte.modelData.text }
                }
                MouseArea { id: griff; anchors.fill: parent; hoverEnabled: true; onClicked: karte.nimm() }
            }
        }
    }
    property Item zweite: null
}
