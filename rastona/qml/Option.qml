import QtQuick
import QtQuick.Layouts

// Eine Zeile: Name, Bedienelement, Wert und der Weg zurück zum Skin.
ColumnLayout {
    id: zeile
    required property var modelData
    readonly property var option: modelData
    property var skins: []
    property var grundwert
    property var wert
    property bool eigen: false
    readonly property bool lang: option.art === "reihe"
    signal gewaehlt(var neu)
    signal zuruecksetzen()
    spacing: 2

    RowLayout {
        spacing: 10
        Schrift {
            Layout.preferredWidth: zeile.lang ? -1 : zeile.option.bild ? 120 : 200
            Layout.fillWidth: zeile.lang
            Layout.alignment: zeile.option.bild ? Qt.AlignTop : Qt.AlignVCenter
            text: zeile.option.name
            wrapMode: Text.WordWrap
            font.weight: zeile.eigen ? Font.Bold : Font.Normal
        }
        Loader {
            visible: !zeile.lang
            Layout.fillWidth: true
            sourceComponent: zeile.option.bild ? platz : ({ regler: regler, farbe: farbwahl, schalter: schalter, wahl: auswahl })[zeile.option.art]
        }
        Bildknopf {
            opacity: zeile.eigen ? 1 : 0
            enabled: zeile.eigen
            bild: "widerruf"
            text: zeile.option.name + " zurücksetzen"
            onClicked: zeile.zuruecksetzen()
        }
    }
    Schrift {
        visible: text !== ""
        Layout.fillWidth: true
        text: zeile.option.hilfe || ""
        opacity: .75
        wrapMode: Text.WordWrap
        font.pixelSize: 12
    }

    Loader {        // braucht die ganze Breite
        active: zeile.lang
        visible: active
        Layout.fillWidth: true
        Layout.topMargin: 4
        sourceComponent: Reihenfolge {
            name: zeile.option.name
            werte: zeile.option.werte
            wert: String(zeile.wert)
            onGewaehlt: neu => zeile.gewaehlt(neu)
        }
    }

    Component {
        id: regler
        RowLayout {
            spacing: 10
            Schieber {
                id: schieber
                Layout.fillWidth: true
                from: zeile.option.von
                to: zeile.option.bis
                stepSize: zeile.option.schritt
                snapMode: Schieber.NoSnap
                Accessible.name: zeile.option.name
                onMoved: zeile.gewaehlt(Math.round(value))
                // Beim Ziehen führt die Hand, sonst der gespeicherte Wert.
                Binding on value {
                    when: !schieber.pressed
                    value: Number(zeile.wert)
                    restoreMode: Binding.RestoreNone
                }
            }
            Schrift {
                Layout.preferredWidth: 58
                horizontalAlignment: Text.AlignRight
                text: Math.round(schieber.value) + (zeile.option.einheit ? " " + zeile.option.einheit : "")
            }
        }
    }
    Component {
        id: schalter
        Umschalter {
            Accessible.name: zeile.option.name
            checked: zeile.wert === true
            onToggled: zeile.gewaehlt(checked)
        }
    }
    Component {
        id: auswahl
        Auswahl {
            readonly property var paare: {
                const feste = Object.entries(zeile.option.werte).map(([k, v]) => ({ kennung: k, text: v }));
                return zeile.option.id === "hintergrund" ? zeile.skins.map(s => ({ kennung: s.id, text: s.name })).concat(feste) : feste;
            }
            Accessible.name: zeile.option.name
            model: paare
            textRole: "text"
            valueRole: "kennung"
            currentIndex: paare.findIndex(p => p.kennung === zeile.wert)
            onActivated: i => zeile.gewaehlt(paare[i].kennung)
        }
    }
    Component { id: platz; Leistenplatz {} }
    Component {
        id: farbwahl
        Farbwahl {
            name: zeile.option.name
            wert: String(zeile.wert)
            grundwert: String(zeile.grundwert)
            onGewaehlt: neu => zeile.gewaehlt(neu)
        }
    }
}
