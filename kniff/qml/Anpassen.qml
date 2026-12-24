import QtQuick
import QtQuick.Layouts

// Alle Optionen eines Skins. Welche es gibt, steht in optionen.json; hier ist keine einzeln aufgezählt.
RowLayout {
    id: seite
    property var skin: null
    property var skins: []
    property var geaendert: ({})
    readonly property var gruppen: K.optionen
    signal geaendertVonHand(string option, var wert)
    signal zuruecksetzen(string option)
    spacing: 14


    ListView {
        id: liste
        Layout.preferredWidth: 170
        Layout.fillHeight: true
        interactive: false
        keyNavigationEnabled: true
        activeFocusOnTab: true
        Component.onCompleted: forceActiveFocus()
        model: seite.gruppen
        spacing: 2
        delegate: Zeile {
            required property var modelData
            required property int index
            readonly property bool eigene: modelData.optionen.some(o => o.id in seite.geaendert)
            width: liste.width
            text: modelData.gruppe + (eigene ? "  •" : "")
            highlighted: liste.currentIndex === index
            onClicked: liste.currentIndex = index
        }
    }

    Rollfeld {
        Layout.fillWidth: true
        Layout.fillHeight: true
        contentWidth: availableWidth

        ColumnLayout {
            width: parent.width
            spacing: 14
            Repeater {
                model: seite.gruppen.length > 0 ? seite.gruppen[liste.currentIndex].optionen : []
                Option {
                    Layout.fillWidth: true
                    Layout.rightMargin: 12
                    skins: seite.skins
                    grundwert: seite.skin ? seite.skin.standard[option.id] : undefined
                    eigen: option.id in seite.geaendert
                    wert: eigen ? seite.geaendert[option.id] : grundwert
                    onGewaehlt: neu => seite.geaendertVonHand(option.id, neu)
                    onZuruecksetzen: seite.zuruecksetzen(option.id)
                }
            }
            Knopf {
                visible: liste.currentIndex === 0
                bild: "bild"
                text: "Eigenes Hintergrundbild wählen …"
                onClicked: K.waehleBild()
            }
            Haken {
                visible: liste.currentIndex === liste.count - 1
                text: "Lerntipps zeigen"
                checked: K.tippsAn
                onToggled: K.tippsAn = checked
            }
        }
    }
}
