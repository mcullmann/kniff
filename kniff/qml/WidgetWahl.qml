import QtQuick
import QtQuick.Layouts

// Alle Arten von Widgets zum Aussuchen, nach Lebensbereich oder Suchwort. Jede darf es mehrmals geben.
Rollfeld {
    id: wahl
    readonly property int hoehe: Math.max(inhalt.implicitHeight, 420)
    property string fuer: ""
    readonly property string wort: suche.text.trim().toLowerCase()
    signal gewaehlt(string art)
    contentWidth: availableWidth
    onVisibleChanged: if (visible) suche.forceActiveFocus()
    Component.onCompleted: if (visible) suche.forceActiveFocus()
    Column {
        id: inhalt
        width: wahl.availableWidth
        spacing: 10
        RowLayout {
            width: parent.width
            spacing: 6
            Repeater {
                model: [["", "Alle"], ["zuhause", "Zuhause"], ["schule", "Schule"], ["arbeit", "Arbeit"], ["spielen", "Spielen"], ["technik", "Technik"]]
                Knopf { required property var modelData; text: modelData[1]; padding: 6; betont: wahl.fuer === modelData[0]; onClicked: wahl.fuer = modelData[0] }
            }
            Item { Layout.fillWidth: true }
            Eingabe {
                id: suche
                Layout.preferredWidth: 240
                placeholderText: "Suchen"
                Accessible.name: "Widget suchen"
                onAccepted: if (karten.count > 0 && wahl.wort !== "") wahl.gewaehlt(karten.model[0].art)
            }
        }
        GridLayout {
            id: gitter
            width: wahl.availableWidth
            columns: 3
            columnSpacing: 10
            rowSpacing: 10
            Repeater {
                id: karten
                model: Widgets.arten.filter(a => (!a.bastler || Widgets.allgemein.bastler) && (wahl.wort !== "" ? (a.name + " " + a.hilfe).toLowerCase().includes(wahl.wort) : wahl.fuer === "" || a.fuer.includes(wahl.fuer)))
                Rectangle {
                    id: kachel
                    required property var modelData
                    Layout.preferredWidth: (gitter.width - 20) / 3
                    implicitHeight: 76
                    radius: Thema.ecke
                    color: Qt.alpha(Thema.text, zeiger.containsMouse ? .13 : .06)
                    border.width: activeFocus ? 2 : 0
                    border.color: Thema.akzent
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.name + ": " + modelData.hilfe
                    Accessible.onPressAction: wahl.gewaehlt(modelData.art)
                    Keys.onReturnPressed: wahl.gewaehlt(modelData.art)
                    Keys.onSpacePressed: wahl.gewaehlt(modelData.art)
                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 12
                        Rectangle {
                            implicitWidth: 44; implicitHeight: 44
                            radius: Thema.ecke
                            color: Thema.akzent
                            Bild { anchors.centerIn: parent; width: 26; height: 26; zeichen: kachel.modelData.bild; farbe: Thema.akzenttext }
                        }
                        ColumnLayout {
                            spacing: 2
                            Schrift { Layout.fillWidth: true; text: kachel.modelData.name; font.weight: Font.DemiBold; elide: Text.ElideRight }
                            Schrift { Layout.fillWidth: true; text: kachel.modelData.hilfe; font.pixelSize: 12; color: Thema.neben; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
                        }
                    }
                    MouseArea { id: zeiger; anchors.fill: parent; hoverEnabled: true; onClicked: wahl.gewaehlt(kachel.modelData.art) }
                }
            }
        }
        Schrift { visible: karten.count === 0; text: "So ein Widget kenne ich nicht."; color: Thema.neben }
        Knopf { visible: !Widgets.allgemein.bastler; text: "Noch eins für Experten"; bild: "runter"; onClicked: Widgets.allgemeinSetzen("bastler", true) }
    }
}
