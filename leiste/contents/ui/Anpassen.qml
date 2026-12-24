import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5

// Alle Optionen eines Skins. Welche es gibt, steht in optionen.json; hier ist keine einzeln aufgezählt.
RowLayout {
    id: seite
    property var skin: null
    property var skins: []
    property string ordner: ""
    property var geaendert: ({})
    property var gruppen: []
    signal geaendertVonHand(string option, var wert)
    signal zuruecksetzen(string option)
    spacing: 14

    P5.DataSource {
        engine: "executable"
        connectedSources: seite.ordner ? ["cat '" + seite.ordner.replace(/'/g, "'\\''") + "/optionen.json'"] : []
        onNewData: (quelle, daten) => {
            try {
                seite.gruppen = JSON.parse(daten.stdout);
                liste.itemAtIndex(0)?.forceActiveFocus();
            } catch (e) {
                console.warn("optionen.json:", e);
            }
            disconnectSource(quelle);
        }
    }

    ListView {
        id: liste
        Layout.preferredWidth: 170
        Layout.fillHeight: true
        interactive: false
        keyNavigationEnabled: true
        activeFocusOnTab: true
        model: seite.gruppen
        spacing: 2
        delegate: PC.ItemDelegate {
            required property var modelData
            required property int index
            readonly property bool eigene: modelData.optionen.some(o => o.id in seite.geaendert)
            width: liste.width
            text: modelData.gruppe + (eigene ? "  •" : "")
            highlighted: liste.currentIndex === index
            onClicked: liste.currentIndex = index
        }
    }

    PC.ScrollView {
        Layout.fillWidth: true
        Layout.fillHeight: true
        PC.ScrollBar.horizontal.policy: PC.ScrollBar.AlwaysOff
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
            PC.CheckBox {
                visible: liste.currentIndex === liste.count - 1
                text: "Lerntipps zeigen"
                checked: Plasmoid.configuration.tippsAn
                onToggled: Plasmoid.configuration.tippsAn = checked
            }
        }
    }
}
