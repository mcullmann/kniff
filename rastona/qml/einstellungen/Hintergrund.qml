import QtQuick
import ".."

// Hintergrundbild: die Bilder der Skins und ein eigenes.
Column {
    id: seite
    readonly property string jetzt: K.skin.werte.hintergrund
    spacing: 12
    Knopf { bild: "bild"; betont: true; text: K.eigenesBild ? "Anderes eigenes Bild wählen …" : "Eigenes Bild wählen …"; onClicked: K.waehleBild() }
    Grid {
        id: gitter
        width: parent.width
        columns: Math.max(2, Math.floor((width + 12) / 190))
        spacing: 12
        Repeater {
            model: (K.eigenesBild ? [{ id: "bleibt", name: "Mein Bild" }] : []).concat(K.alleSkins.filter(s => !s.basis))     // eigene Skins haben das Bild ihrer Grundlage
            Rectangle {
                id: kachel
                required property var modelData
                readonly property bool an: seite.jetzt === modelData.id
                width: (gitter.width - (gitter.columns - 1) * 12) / gitter.columns
                height: width * .6
                radius: Thema.kaertchen
                color: Qt.alpha(Thema.text, .08)
                border.width: an || activeFocus ? 3 : 0
                border.color: Thema.akzent
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: "Hintergrund " + modelData.name
                Keys.onReturnPressed: K.anpassen("hintergrund", modelData.id)
                Keys.onSpacePressed: K.anpassen("hintergrund", modelData.id)
                Image {
                    anchors { fill: parent; margins: 4 }
                    asynchronous: true
                    source: kachel.modelData.id === "bleibt" ? K.eigenesBild : "image://rastona/vorschau/" + kachel.modelData.id
                    sourceSize.width: 380
                    fillMode: Image.PreserveAspectCrop
                    clip: true
                }
                Rectangle {
                    anchors { left: parent.left; bottom: parent.bottom; margins: 10 }
                    width: name.implicitWidth + 14; height: 22; radius: 4
                    color: "#b0101820"
                    Schrift { id: name; anchors.centerIn: parent; text: kachel.modelData.name; color: "white"; font.pixelSize: 13 }
                }
                MouseArea { anchors.fill: parent; onClicked: K.anpassen("hintergrund", kachel.modelData.id) }
            }
        }
    }
}
