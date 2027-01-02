import QtQuick
import ".."

// Alle Skins im Kleinen. Ein Klick oder eine Pfeiltaste mit Eingabe schaltet sofort um.
Item {
    id: wahl
    signal weiter()
    readonly property var skins: K.alleSkins
    readonly property string aktuell: K.skin.id
    GridView {
        id: gitter
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: hinweis.top; bottomMargin: 6 }
        readonly property int spalten: Math.max(2, Math.floor(width / 190))
        cellWidth: Math.floor(width / spalten)
        cellHeight: Math.min(158, Math.max(118, Math.floor(height / Math.ceil(count / spalten))))
        clip: true
        interactive: contentHeight > height
        activeFocusOnTab: true
        keyNavigationEnabled: true
        model: wahl.skins
        currentIndex: 0
        Component.onCompleted: currentIndex = Math.max(0, wahl.skins.findIndex(s => s.id === wahl.aktuell))
        function nimm() {
            const s = wahl.skins[currentIndex];
            if (s.id === wahl.aktuell) wahl.weiter(); else K.skinSetzen(s.id);
        }
        Keys.onReturnPressed: nimm()
        Keys.onEnterPressed: nimm()
        Keys.onSpacePressed: nimm()
        delegate: Item {
            id: karte
            required property var modelData
            required property int index
            readonly property bool an: modelData.id === wahl.aktuell
            width: gitter.cellWidth
            height: gitter.cellHeight
            Accessible.role: Accessible.RadioButton
            Accessible.name: modelData.name
            Accessible.checked: an
            Accessible.onPressAction: K.skinSetzen(modelData.id)
            Rectangle {
                anchors { fill: parent; margins: 4 }
                radius: Thema.kaertchen
                color: karte.an || zeiger.containsMouse || gitter.activeFocus && gitter.currentIndex === karte.index ? Qt.alpha(Thema.akzent, .26) : "transparent"
                border.width: karte.an ? 2 : 0
                border.color: Thema.akzent
            }
            Miniatur {
                id: bild
                x: 10; y: 10
                width: parent.width - 20
                height: parent.height - 44
                skin: karte.modelData
                werte: karte.modelData.standard
            }
            Schrift {
                anchors { top: bild.bottom; topMargin: 6; left: bild.left; right: bild.right }
                text: karte.modelData.name
                elide: Text.ElideRight
                font.weight: karte.an ? Font.Bold : Font.Normal
            }
            MouseArea {
                id: zeiger
                anchors.fill: parent
                hoverEnabled: true
                onClicked: { gitter.currentIndex = karte.index; if (!karte.an) K.skinSetzen(karte.modelData.id); }
            }
        }
    }
    // Manche Skins ändern auch die Bedienung; das soll niemanden überraschen.
    Schrift {
        id: hinweis
        readonly property var s: wahl.skins.find(s => s.id === wahl.aktuell) || {}
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: s.bringt ? implicitHeight : 0
        text: s.bringt ? "„" + s.name + "“ ändert auch die Bedienung: " + s.bringt + "." : ""
        color: Thema.neben
        wrapMode: Text.WordWrap
    }
}
