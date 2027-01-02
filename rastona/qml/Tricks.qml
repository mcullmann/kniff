import QtQuick
import QtQuick.Layouts
import "Tipps.js" as Tipps

// Sammlung aller Tricks. Ein Klick gibt den Stern oder nimmt ihn zurück; dann kommt der Tipp wieder.
FocusScope {
    id: sammlung
    readonly property int breite: 760
    readonly property int hoehe: spalte.implicitHeight + 28
    readonly property bool figur: K.skin.werte.figur
    readonly property var alle: Tipps.lernbar(Werk.tasten)
    readonly property var gelernt: K.gelernt
    readonly property int geschafft: alle.filter(t => gelernt.indexOf(t.id) >= 0).length
    readonly property var naechster: alle.find(t => gelernt.indexOf(t.id) < 0) || null

    function wechsle(kennung) {
        K.gelernt = gelernt.indexOf(kennung) >= 0 ? gelernt.filter(k => k !== kennung) : gelernt.concat([kennung]);
    }

    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
        spacing: 12
        RowLayout {
            spacing: 12
            Image {
                visible: sammlung.figur
                source: "../daten/funki.svg"
                sourceSize: Qt.size(144, 160)
                Layout.preferredWidth: 72
                Layout.preferredHeight: 80
            }
            ColumnLayout {
                spacing: 6
                Ueberschrift { text: "Deine Tricks" }
                Schrift {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    text: sammlung.naechster
                        ? sammlung.geschafft + " von " + sammlung.alle.length + " geschafft. Als Nächstes: " + sammlung.naechster.name
                        : "Alle " + sammlung.alle.length + " Tricks geschafft. Stark!"
                }
                Fortschritt {
                    Layout.fillWidth: true
                    to: sammlung.alle.length
                    value: sammlung.geschafft
                }
            }
        }
        GridLayout {
            columns: 2
            columnSpacing: 8
            rowSpacing: 6
            Repeater {
                model: sammlung.alle
                Rectangle {
                    id: trick
                    required property var modelData
                    readonly property bool kann: sammlung.gelernt.indexOf(modelData.id) >= 0
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    implicitHeight: 46
                    radius: Thema.kaertchen
                    color: kann ? Qt.alpha(Thema.akzent, .32) : Qt.alpha(Thema.text, zeiger.containsMouse ? .12 : .05)
                    border.width: activeFocus ? 2 : 0
                    border.color: Thema.akzent
                    activeFocusOnTab: true
                    Keys.onSpacePressed: sammlung.wechsle(modelData.id)
                    Keys.onReturnPressed: sammlung.wechsle(modelData.id)
                    Accessible.role: Accessible.CheckBox
                    Accessible.checked: kann
                    Accessible.name: modelData.name
                    Accessible.onPressAction: sammlung.wechsle(modelData.id)
                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: 8
                        spacing: 6
                        Bild {
                            Layout.preferredWidth: 22
                            Layout.preferredHeight: 22
                            zeichen: trick.kann ? "sternvoll" : "stern"
                        }
                        Schrift {
                            Layout.fillWidth: true
                            text: trick.modelData.name
                            elide: Text.ElideRight
                        }
                        Repeater {
                            model: trick.modelData.tasten
                            Taste { required property string modelData; text: modelData; schrift: Thema.text; groesse: 11 }
                        }
                    }
                    MouseArea {
                        id: zeiger
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: sammlung.wechsle(trick.modelData.id)
                    }
                }
            }
        }
        Schrift {
            text: "Klick auf einen Trick, wenn du ihn kannst. Noch ein Klick, und der Tipp kommt wieder."
            opacity: .75
        }
    }
}
