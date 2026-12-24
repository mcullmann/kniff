import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

// Eine Zeile: Name, Bedienelement, Wert und der Weg zurück zum Skin.
ColumnLayout {
    id: zeile
    required property var modelData
    readonly property var option: modelData
    property var skins: []
    property var grundwert
    property var wert
    property bool eigen: false
    signal gewaehlt(var neu)
    signal zuruecksetzen()
    spacing: 2

    RowLayout {
        spacing: 10
        PC.Label {
            Layout.preferredWidth: 200
            text: zeile.option.name
            wrapMode: Text.WordWrap
            font.weight: zeile.eigen ? Font.Bold : Font.Normal
        }
        Loader {
            Layout.fillWidth: true
            sourceComponent: ({ regler: regler, farbe: farbwahl, schalter: schalter, wahl: auswahl })[zeile.option.art]
        }
        PC.ToolButton {
            opacity: zeile.eigen ? 1 : 0
            enabled: zeile.eigen
            icon.name: "edit-undo"
            text: zeile.option.name + " zurücksetzen"
            display: PC.ToolButton.IconOnly
            onClicked: zeile.zuruecksetzen()
            PC.ToolTip.visible: hovered
            PC.ToolTip.text: "Wie im Skin"
        }
    }
    PC.Label {
        visible: text !== ""
        Layout.fillWidth: true
        text: zeile.option.hilfe || ""
        opacity: .75
        wrapMode: Text.WordWrap
        font: Kirigami.Theme.smallFont
    }

    Component {
        id: regler
        RowLayout {
            spacing: 10
            PC.Slider {
                id: schieber
                Layout.fillWidth: true
                from: zeile.option.von
                to: zeile.option.bis
                stepSize: zeile.option.schritt
                snapMode: PC.Slider.NoSnap
                Accessible.name: zeile.option.name
                onMoved: zeile.gewaehlt(Math.round(value))
                // Beim Ziehen führt die Hand, sonst der gespeicherte Wert.
                Binding on value {
                    when: !schieber.pressed
                    value: Number(zeile.wert)
                    restoreMode: Binding.RestoreNone
                }
            }
            PC.Label {
                Layout.preferredWidth: 58
                horizontalAlignment: Text.AlignRight
                text: Math.round(schieber.value) + (zeile.option.einheit ? " " + zeile.option.einheit : "")
            }
        }
    }
    Component {
        id: schalter
        PC.Switch {
            Accessible.name: zeile.option.name
            checked: zeile.wert === true
            onToggled: zeile.gewaehlt(checked)
        }
    }
    Component {
        id: auswahl
        PC.ComboBox {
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
