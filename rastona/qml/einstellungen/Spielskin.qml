import QtQuick
import ".."

// Welcher Skin im Spielmodus zu sehen ist: erst eine Reihe, auf Wunsch alle.
Karte {
    id: karte
    titel: "Skin im Spielmodus"
    readonly property string wahl: R.werte["spiel.skin"]
    property bool alle: false
    // Der gewählte steht vorn, dann „Arena“, der Skin für Spieler, danach die dunklen: Sie blenden neben dem Spiel nicht.
    readonly property var skins: {
        const dunkel = K.alleSkins.filter(s => s.dunkel), hell = K.alleSkins.filter(s => !s.dunkel);
        const folge = dunkel.concat(hell), vorn = [erster, "arena"];
        return folge.filter(s => s.id === erster).concat(folge.filter(s => s.id === "arena" && erster !== "arena"), folge.filter(s => vorn.indexOf(s.id) < 0));
    }
    property string erster: ""
    Component.onCompleted: erster = wahl

    Schrift {
        width: karte.width
        leftPadding: 16; rightPadding: 16; topPadding: 10
        wrapMode: Text.WordWrap
        color: Thema.neben
        font.pixelSize: 13
        text: "Gilt nur, solange der Spielmodus an ist. Danach kommt dein gewohnter Skin zurück."
    }
    Item {
        width: karte.width
        height: gitter.height + 20
        Grid {
            id: gitter
            x: 12; y: 10
            width: parent.width - 24
            columns: Math.max(2, Math.floor((width + 8) / 168))
            spacing: 8
            Repeater {
                model: [null].concat(karte.alle ? karte.skins : karte.skins.slice(0, gitter.columns - 1))
                Rectangle {
                    id: kachel
                    required property var modelData
                    readonly property string kennung: modelData ? modelData.id : ""
                    readonly property string name: modelData ? modelData.name : "Bleibt, wie er ist"
                    readonly property bool an: karte.wahl === kennung
                    function nimm() { R.setze("spiel.skin", kennung); }
                    width: (gitter.width - (gitter.columns - 1) * 8) / gitter.columns
                    height: bild.height + 38
                    radius: Thema.kaertchen
                    color: maus.containsMouse || activeFocus ? Qt.alpha(Thema.akzent, .22) : "transparent"
                    border.width: an ? 2 : activeFocus ? 1 : 0
                    border.color: Thema.akzent
                    activeFocusOnTab: true
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: "Skin im Spielmodus: " + name
                    Accessible.checked: an
                    Accessible.onPressAction: nimm()
                    Keys.onReturnPressed: nimm()
                    Keys.onSpacePressed: nimm()
                    Loader {
                        id: bild
                        x: 7; y: 7
                        width: parent.width - 14; height: Math.round(width * .56)
                        sourceComponent: kachel.modelData ? miniatur : bleibt
                        Component { id: miniatur; Miniatur { skin: kachel.modelData; werte: kachel.modelData.standard } }
                        Component {
                            id: bleibt
                            Rectangle {
                                radius: Thema.kaertchen
                                color: Qt.alpha(Thema.text, .07)
                                Bild { anchors.centerIn: parent; width: 26; height: 26; zeichen: "haken" }
                            }
                        }
                    }
                    Schrift {
                        anchors { left: bild.left; right: bild.right; top: bild.bottom; topMargin: 6 }
                        text: kachel.name
                        elide: Text.ElideRight
                        font.weight: kachel.an ? Font.DemiBold : Font.Normal
                    }
                    MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; onClicked: kachel.nimm() }
                }
            }
        }
    }
    Item {
        width: karte.width
        height: knopf.height + 14
        Knopf { id: knopf; x: 16; bild: karte.alle ? "hoch" : "runter"; text: karte.alle ? "Weniger zeigen" : "Alle Skins zeigen"; onClicked: karte.alle = !karte.alle }
    }
}
