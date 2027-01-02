import QtQuick
import QtQuick.Layouts

// Auswahl aller Skins: Pfeiltasten und Eingabe, die Zahl, oder ein Klick.
FocusScope {
    id: wahl
    property string aktuell: ""
    readonly property var skins: K.alleSkins
    property var geaendert: ({})
    property bool beschaeftigt: false
    property string ziel: K.nimmZiel()      // Gruppe, die gleich offen sein soll
    property string neu: Neues.nimmSkin()       // aus „Neu in Rastona“: diesen Skin einrahmen
    property bool offen: ziel !== ""  // Bereich "Anpassen"; zu, bis man ihn aufmacht
    readonly property var skin: skins.find(s => s.id === aktuell) || null
    signal gewaehlt(string kennung)
    signal anpassen(string option, var wert)
    signal zuruecksetzen(string option)

    readonly property int breite: 4 * 200 + 40
    readonly property int hoehe: spalte.implicitHeight + 24


    ColumnLayout {
        id: spalte
        anchors { fill: parent; margins: 12 }
        spacing: 10
        RowLayout {
            spacing: 8
            Ueberschrift {
                Layout.fillWidth: true
                text: wahl.offen && wahl.skin ? wahl.skin.name + " anpassen" : "Skin wählen"
            }
            Knopf {
                visible: wahl.offen
                enabled: Object.keys(wahl.geaendert).length > 0
                text: "Alles zurücksetzen"
                bild: "widerruf"
                onClicked: wahl.zuruecksetzen("")
            }
            Knopf {
                enabled: wahl.skin !== null
                text: wahl.offen ? "Zurück zu den Skins" : "Anpassen …"
                bild: wahl.offen ? "zurueck" : "regler"
                onClicked: {
                    wahl.offen = !wahl.offen;
                    if (!wahl.offen) {
                        gitter.forceActiveFocus();
                    }
                }
            }
        }
        Loader {
            active: wahl.offen
            visible: active
            Layout.fillWidth: true
            Layout.preferredHeight: gitter.hoehe
            sourceComponent: Anpassen {
                ziel: wahl.ziel
                skin: wahl.skin
                skins: wahl.skins
                geaendert: wahl.geaendert
                onGeaendertVonHand: (option, wert) => wahl.anpassen(option, wert)
                onZuruecksetzen: option => wahl.zuruecksetzen(option)
            }
        }
        GridView {
            id: gitter
            visible: !wahl.offen
            readonly property int hoehe: Math.min(4, Math.max(3, Math.ceil(count / Math.max(1, Math.floor(width / cellWidth))))) * cellHeight
            Layout.fillWidth: true
            Layout.fillHeight: true         // auf kleinen Bildschirmen ist die Klappe niedriger, als sie sein möchte
            Layout.preferredHeight: hoehe
            snapMode: GridView.SnapToRow
            cellWidth: 200
            cellHeight: 158
            focus: true
            currentIndex: Math.max(0, wahl.skins.findIndex(s => s.id === (wahl.neu || wahl.aktuell)))
            // Der gewählte Skin steht gleich im Blick.
            Component.onCompleted: Qt.callLater(() => positionViewAtIndex(Math.max(0, currentIndex - Math.max(1, Math.floor(width / cellWidth))), GridView.Beginning))
            interactive: contentHeight > height
            clip: true
            keyNavigationEnabled: true
            model: wahl.skins
            Keys.onReturnPressed: wahl.gewaehlt(wahl.skins[currentIndex].id)
            Keys.onEnterPressed: wahl.gewaehlt(wahl.skins[currentIndex].id)
            delegate: Item {
                id: karte
                required property var modelData
                required property int index
                width: gitter.cellWidth
                height: gitter.cellHeight
                Accessible.role: Accessible.Button
                Accessible.name: modelData.name
                Accessible.onPressAction: wahl.gewaehlt(modelData.id)
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 4
                    radius: Thema.kaertchen
                    color: Qt.alpha(Thema.akzent, gitter.currentIndex === karte.index ? .28 : zeiger.containsMouse ? .1 : 0)
                    Behavior on color { ColorAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
                    border.width: karte.modelData.id === wahl.aktuell ? 2 : 0
                    border.color: Thema.akzent
                }
                Rectangle {
                    visible: karte.modelData.id === wahl.neu
                    anchors.fill: parent
                    anchors.margins: 2
                    radius: Thema.kaertchen
                    color: "transparent"
                    border.width: 4
                    border.color: "#ff8a4c"
                }
                Miniatur {
                    id: bild
                    x: 10; y: 10
                    width: parent.width - 20
                    height: 108
                    skin: karte.modelData
                    // Der gewählte Skin zeigt sich so, wie er gerade eingestellt ist.
                    werte: karte.modelData.id === wahl.aktuell ? Object.assign({}, karte.modelData.standard, wahl.geaendert) : karte.modelData.standard
                }
                Schrift {
                    anchors { top: bild.bottom; topMargin: 6; left: bild.left; right: bild.right }
                    text: karte.modelData.nummer + "  " + karte.modelData.name
                    elide: Text.ElideRight
                    font.weight: karte.modelData.id === wahl.aktuell ? Font.Bold : Font.Normal
                }
                MouseArea {
                    id: zeiger
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: wahl.gewaehlt(karte.modelData.id)
                }
                Bildknopf {
                    visible: !!karte.modelData.datei && (zeiger.containsMouse || hovered)
                    x: parent.width - width - 12; y: 12
                    bild: "muell"
                    groesse: 16
                    text: "Diesen eigenen Skin entfernen"
                    onClicked: K.skinWeg(karte.modelData.id)
                    background: Rectangle { radius: Thema.ecke; color: Thema.grund; border.color: Qt.alpha(Thema.text, .3) }
                }
            }
        }
        // Manche Skins ändern auch die Bedienung; das soll niemanden überraschen.
        RowLayout {
            visible: !wahl.offen && !!wahl.skin && !!wahl.skin.bringt
            spacing: 10
            Schrift {
                Layout.fillWidth: true
                text: visible ? "„" + wahl.skin.name + "“ ändert auch die Bedienung: " + wahl.skin.bringt + "." : ""
                wrapMode: Text.WordWrap
                color: Thema.neben
            }
            Haken {
                checked: R.werte["skin.bedienung"]
                Accessible.name: "Skins dürfen auch die Bedienung ändern"
                onToggled: R.setze("skin.bedienung", checked)
            }
        }
    }
}
