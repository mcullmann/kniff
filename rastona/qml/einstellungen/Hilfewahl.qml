import QtQuick
import ".."

// „Was fällt dir schwer?“: Jede Karte schaltet alles ein, was dabei hilft. Noch einmal gewählt, ist es wieder aus.
Karte {
    id: karte
    titel: "Was fällt dir schwer?"
    readonly property var karten: JSON.parse(Hilfen.karten)
    Column {
        width: parent.width
        padding: 12
        spacing: 12
        Grid {
            id: gitter
            width: parent.width - 28
            columns: width < 460 ? 1 : 2
            spacing: 10
            Repeater {
                model: karte.karten
                Rectangle {
                    id: feld
                    required property var modelData
                    readonly property bool an: Object.entries(modelData.werte).every(([k, v]) => typeof v === "number" ? R.werte[k] >= v : R.werte[k] === v)       // wie genug() in hilfen.py
                    width: (gitter.width - (gitter.columns - 1) * gitter.spacing) / gitter.columns
                    height: Math.max(84, worte.height + 24)
                    radius: Thema.kaertchen
                    color: an ? Qt.alpha(Thema.akzent, .25) : Qt.alpha(Thema.text, zeiger.pressed ? .14 : zeiger.containsMouse ? .1 : .05)
                    border { width: an || activeFocus ? 2 : 1; color: an || activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .15) }
                    activeFocusOnTab: true
                    Accessible.role: Accessible.CheckBox
                    Accessible.name: modelData.name
                    Accessible.description: modelData.text
                    Accessible.checkable: true
                    Accessible.checked: an
                    Accessible.onPressAction: Hilfen.waehle(modelData.id)
                    Accessible.onToggleAction: Hilfen.waehle(modelData.id)
                    Keys.onReturnPressed: Hilfen.waehle(modelData.id)
                    Keys.onSpacePressed: Hilfen.waehle(modelData.id)
                    Bild { x: 16; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; zeichen: feld.an ? "haken" : feld.modelData.bild }
                    Column {
                        id: worte
                        x: 60; anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - x - 12
                        spacing: 4
                        Schrift { width: parent.width; text: feld.modelData.name; font.pixelSize: 16; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                        Schrift { width: parent.width; text: feld.an ? "Ist an. Noch einmal anklicken schaltet es aus." : feld.modelData.text; color: Thema.neben; font.pixelSize: 13; wrapMode: Text.WordWrap }
                    }
                    MouseArea { id: zeiger; anchors.fill: parent; hoverEnabled: true; onClicked: { feld.forceActiveFocus(); Hilfen.waehle(feld.modelData.id); } }
                }
            }
        }
        Schrift { width: parent.width - 28; wrapMode: Text.WordWrap; color: Thema.neben; font.pixelSize: 13; text: "Du kannst mehreres wählen. Noch einmal anklicken schaltet es wieder aus. Darunter lässt sich alles einzeln einstellen." }
    }
}
