import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC
import org.kde.plasma.plasma5support as P5

// Auswahl aller Skins: Pfeiltasten und Eingabe, die Zahl, oder ein Klick.
FocusScope {
    id: wahl
    property string aktuell: ""
    property string ordner: ""
    property var skins: []
    property var geaendert: ({})
    property bool beschaeftigt: false
    property bool offen: false  // Bereich "Anpassen"; zu, bis man ihn aufmacht
    readonly property var skin: skins.find(s => s.id === aktuell) || null
    signal gewaehlt(string kennung)
    signal anpassen(string option, var wert)
    signal zuruecksetzen(string option)

    readonly property int breite: 4 * 200 + 40
    readonly property int hoehe: spalte.implicitHeight + 24

    P5.DataSource {
        engine: "executable"
        connectedSources: wahl.ordner ? ["cat '" + wahl.ordner.replace(/'/g, "'\\''") + "/skins.json'"] : []
        onNewData: (quelle, daten) => {
            try {
                wahl.skins = JSON.parse(daten.stdout);
                gitter.currentIndex = Math.max(0, wahl.skins.findIndex(s => s.id === wahl.aktuell));
            } catch (e) {
                console.warn("skins.json:", e);
            }
            disconnectSource(quelle);
        }
    }

    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
        spacing: 10
        RowLayout {
            spacing: 8
            Kirigami.Heading {
                Layout.fillWidth: true
                level: 2
                text: wahl.offen && wahl.skin ? wahl.skin.name + " anpassen" : "Skin wählen"
            }
            PC.Button {
                visible: wahl.offen
                enabled: Object.keys(wahl.geaendert).length > 0
                text: "Alles zurücksetzen"
                icon.name: "edit-undo"
                onClicked: wahl.zuruecksetzen("")
            }
            PC.Button {
                enabled: wahl.skin !== null
                text: wahl.offen ? "Zurück zu den Skins" : "Anpassen …"
                icon.name: wahl.offen ? "go-previous" : "configure"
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
                skin: wahl.skin
                skins: wahl.skins
                ordner: wahl.ordner
                geaendert: wahl.geaendert
                onGeaendertVonHand: (option, wert) => wahl.anpassen(option, wert)
                onZuruecksetzen: option => wahl.zuruecksetzen(option)
            }
        }
        GridView {
            id: gitter
            visible: !wahl.offen
            readonly property int hoehe: Math.ceil(count / 4) * cellHeight
            Layout.fillWidth: true
            Layout.preferredHeight: hoehe
            cellWidth: 200
            cellHeight: 158
            focus: true
            interactive: false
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
                    radius: 8
                    color: gitter.currentIndex === karte.index || zeiger.containsMouse ? Qt.alpha(Kirigami.Theme.highlightColor, .28) : "transparent"
                    border.width: karte.modelData.id === wahl.aktuell ? 2 : 0
                    border.color: Kirigami.Theme.highlightColor
                }
                Item {
                    id: bild
                    x: 10; y: 10
                    width: parent.width - 20
                    height: 108
                    clip: true
                    Image {
                        anchors.fill: parent
                        source: "file://" + wahl.ordner + "/hintergrund/" + karte.modelData.id + ".svg"
                        sourceSize: Qt.size(400, 250)
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                    }
                    // kleine Leiste an der richtigen Seite
                    Rectangle {
                        readonly property var l: karte.modelData.leiste
                        readonly property bool links: l.seite === "links"
                        readonly property int m: l.schwebend ? 4 : 0
                        x: m
                        width: links ? 14 : parent.width - 2 * m
                        height: links ? parent.height : 14
                        y: links ? 0 : parent.height - height - m
                        radius: l.schwebend ? 4 : 0
                        color: l.fuellung[l.fuellung.length - 1]
                        border.width: l.lichtkante || l.rand ? 1 : 0
                        border.color: l.lichtkante || l.rand || "transparent"
                        Grid {
                            x: 4; y: 4
                            spacing: 4
                            rows: parent.links ? -1 : 1
                            columns: parent.links ? 1 : -1
                            Repeater {
                                model: 4
                                Rectangle { width: 6; height: 6; radius: 1; color: index < 1 ? parent.parent.l.akzent : parent.parent.l.text; required property int index }
                            }
                        }
                    }
                }
                PC.Label {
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
            }
        }
    }
}
