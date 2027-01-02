import QtQuick
import QtQuick.Layouts

// Alle Arten von Widgets zum Aussuchen, nach Lebensbereich oder Suchwort. Jede darf es mehrmals geben.
Rollfeld {
    id: wahl
    readonly property int hoehe: Math.max(inhalt.implicitHeight, 420)
    property string fuer: ""
    property string ort: ""             // wohin das neue Widget kommt (Widgets.docke)
    readonly property var vorhanden: JSON.parse(Widgets.bestand).da.reduce((z, w) => { z[w.art] = (z[w.art] || 0) + 1; return z; }, {})
    function trifft(a) { const t = (a.name + " " + a.hilfe + " " + (a.worte || "")).toLowerCase(); return wort.split(/\s+/).every(w => t.includes(w)); }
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
            Auswahl {
                readonly property var orte: [["", "Kommt hinter die Uhr"], ["tisch", "Kommt auf den Schreibtisch"], ["vorn", "Kommt in den Vordergrund"], ["links", "Kommt an den linken Rand"], ["rechts", "Kommt an den rechten Rand"], ["oben", "Kommt an den oberen Rand"]]
                Layout.preferredWidth: 220
                Accessible.name: "Wohin das neue Widget kommt"
                model: orte.map(o => o[1])
                currentIndex: orte.findIndex(o => o[0] === wahl.ort)
                onActivated: i => wahl.ort = orte[i][0]
            }
            Eingabe {
                id: suche
                Layout.preferredWidth: 190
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
                model: Widgets.arten.filter(a => (!a.bastler || Widgets.allgemein.bastler) && (wahl.wort !== "" ? wahl.trifft(a) : wahl.fuer === "" || a.fuer.includes(wahl.fuer)))
                Rectangle {
                    id: kachel
                    required property var modelData
                    readonly property int da: wahl.vorhanden[modelData.art] || 0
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
                            RowLayout {
                                spacing: 4
                                Schrift { Layout.fillWidth: true; text: kachel.modelData.name; font.weight: Font.DemiBold; elide: Text.ElideRight }
                                Bild { visible: kachel.da > 0; Layout.preferredWidth: 13; Layout.preferredHeight: 13; zeichen: "haken"; farbe: Thema.neben }
                                Schrift { visible: kachel.da > 0; text: kachel.da > 1 ? kachel.da + "-mal da" : "ist da"; font.pixelSize: 13; color: Thema.neben }
                            }
                            Schrift { Layout.fillWidth: true; text: kachel.modelData.hilfe; font.pixelSize: 13; color: Thema.neben; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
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
