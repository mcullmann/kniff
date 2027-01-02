import QtQuick
import QtQuick.Layouts

// Alle Optionen eines Skins. Welche es gibt, steht in optionen.json; hier ist keine einzeln aufgezählt.
RowLayout {
    id: seite
    property var skin: null
    property var skins: []
    property var geaendert: ({})
    // Ohne „Erweitert“ stehen hier nur die wenigen Einstellungen, die fast jeder braucht.
    readonly property var alle: JSON.parse(K.optionen)
    property string ziel: ""            // diese Gruppe gleich aufschlagen, auch ohne „Erweitert“
    readonly property var gruppen: K.erweitert || ziel ? alle
        : [{ gruppe: "Einfach", optionen: alle.reduce((a, g) => a.concat(g.optionen.filter(o => o.einfach)), []) }]
    function wert(id) { return id in geaendert ? geaendert[id] : skin ? skin.standard[id] : undefined; }
    // „wenn“: Die Option zählt nur, solange eine andere einen dieser Werte hat, etwa "mauseffekt=lupe|wachsen".
    function gilt(o) {
        if (!o.wenn) return true;
        const [id, werte] = o.wenn.split("=");
        return werte.split("|").includes(String(wert(id)));
    }
    signal geaendertVonHand(string option, var wert)
    signal zuruecksetzen(string option)
    spacing: 12


    ColumnLayout {
        Layout.preferredWidth: 176
        Layout.maximumWidth: 176
        Layout.fillHeight: true
        ListView {
            id: liste
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            keyNavigationEnabled: true
            activeFocusOnTab: true
            Component.onCompleted: {
                forceActiveFocus();
                // Erst wenn alles steht: Ein Wechsel mitten im Aufbau lässt Qt 6.4 abstürzen.
                if (seite.ziel) Qt.callLater(() => currentIndex = Math.max(0, seite.gruppen.findIndex(g => g.gruppe === seite.ziel)));
            }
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
        Umschalter {
            text: "Erweitert"
            checked: K.erweitert || seite.ziel !== ""
            onToggled: { seite.ziel = ""; K.erweitert = checked; liste.currentIndex = 0; }
        }
    }

    Rollfeld {
        Layout.fillWidth: true
        Layout.fillHeight: true
        contentWidth: availableWidth

        ColumnLayout {
            width: parent.width
            spacing: 12
            Repeater {
                model: (seite.gruppen[Math.max(0, liste.currentIndex)] || { optionen: [] }).optionen
                Option {
                    visible: seite.gilt(option)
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
            // Ein eigener Skin entsteht aus dem jetzigen Aussehen und steht danach neben den anderen.
            ColumnLayout {
                visible: K.erweitert && liste.currentIndex === 0
                Layout.fillWidth: true
                Layout.rightMargin: 12
                spacing: 8
                Schrift { text: "Eigene Skins"; font.weight: Font.DemiBold; Layout.topMargin: 6 }
                RowLayout {
                    spacing: 8
                    Eingabe { id: name; Layout.fillWidth: true; placeholderText: "Name für das jetzige Aussehen"; maximumLength: 40; onAccepted: merken.clicked() }
                    Knopf { id: merken; text: "Merken"; betont: true; enabled: name.text.trim() !== ""; onClicked: { if (enabled && K.skinMerken(name.text.trim())) name.clear(); } }
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Knopf { text: "Skin aus Datei holen …"; bild: "ordner"; onClicked: K.skinHolen() }
                    Knopf { text: "Skin weitergeben …"; bild: "brief"; onClicked: K.skinGeben() }
                    Knopf { text: "Ordner für eigene Regeln"; bild: "stift"; onClicked: K.eigenerOrdner() }
                }
                Schrift {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    color: Thema.neben
                    font.pixelSize: 13
                    text: "In diesem Ordner ergänzt du Rastona um eigene Tasten, Fensterregeln, Effekte und Farben für Programme. Eine Anleitung liegt darin."
                }
            }
            Haken {
                visible: !K.erweitert || liste.currentIndex === liste.count - 1
                text: "Lerntipps zeigen"
                checked: K.tippsAn
                onToggled: K.tippsAn = checked
            }
        }
    }
}
