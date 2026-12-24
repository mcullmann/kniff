import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC
import org.kde.plasma.plasmoid
import "Tipps.js" as Tipps

// Sammlung aller Tricks. Ein Klick gibt den Stern oder nimmt ihn zurück; dann kommt der Tipp wieder.
FocusScope {
    id: sammlung
    readonly property int breite: 760
    readonly property int hoehe: spalte.implicitHeight + 28
    property bool figur: false
    readonly property var alle: Tipps.lernbar()
    readonly property var gelernt: Plasmoid.configuration.gelernt
    readonly property int geschafft: alle.filter(t => gelernt.indexOf(t.id) >= 0).length
    readonly property var naechster: alle.find(t => gelernt.indexOf(t.id) < 0) || null
    signal fertig()

    function wechsle(kennung) {
        Plasmoid.configuration.gelernt = gelernt.indexOf(kennung) >= 0 ? gelernt.filter(k => k !== kennung) : gelernt.concat([kennung]);
    }

    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
        spacing: 12
        RowLayout {
            spacing: 14
            Image {
                visible: sammlung.figur
                source: "../bilder/funki.svg"
                sourceSize: Qt.size(144, 160)
                Layout.preferredWidth: 72
                Layout.preferredHeight: 80
            }
            ColumnLayout {
                spacing: 6
                Kirigami.Heading { level: 2; text: "Deine Tricks" }
                PC.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    text: sammlung.naechster
                        ? sammlung.geschafft + " von " + sammlung.alle.length + " geschafft. Als Nächstes: " + sammlung.naechster.name
                        : "Alle " + sammlung.alle.length + " Tricks geschafft. Stark!"
                }
                PC.ProgressBar {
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
                    radius: 9
                    color: kann ? Qt.alpha(Kirigami.Theme.highlightColor, .32) : Qt.alpha(Kirigami.Theme.textColor, zeiger.containsMouse ? .12 : .05)
                    border.width: activeFocus ? 2 : 0
                    border.color: Kirigami.Theme.focusColor
                    activeFocusOnTab: true
                    Keys.onSpacePressed: sammlung.wechsle(modelData.id)
                    Keys.onReturnPressed: sammlung.wechsle(modelData.id)
                    Accessible.role: Accessible.CheckBox
                    Accessible.checked: kann
                    Accessible.name: modelData.name
                    Accessible.onPressAction: sammlung.wechsle(modelData.id)
                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: 9
                        spacing: 6
                        Kirigami.Icon {
                            Layout.preferredWidth: 22
                            Layout.preferredHeight: 22
                            source: trick.kann ? "starred" : "non-starred"
                        }
                        PC.Label {
                            Layout.fillWidth: true
                            text: trick.modelData.name
                            elide: Text.ElideRight
                        }
                        Repeater {
                            model: trick.modelData.tasten
                            Taste { required property string modelData; text: modelData; schrift: Kirigami.Theme.textColor; groesse: 11 }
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
        PC.Label {
            text: "Klick auf einen Trick, wenn du ihn kannst. Noch ein Klick, und der Tipp kommt wieder."
            opacity: .75
        }
    }
}
