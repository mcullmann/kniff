import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC
import org.kde.plasma.plasmoid
import "Tipps.js" as Tipps

// Die ganze Tastatur auf einen Blick. Farbige Tasten tun etwas zusammen mit Win.
FocusScope {
    id: karte
    readonly property int breite: 984
    readonly property int hoehe: spalte.implicitHeight + 28
    property var trick: null
    signal fertig()

    // Breite einer Taste in Tastenbreiten, wo sie von 1 abweicht
    readonly property var breiten: ({ "Tab": 1.5, "Umschalt": 2.2, "Strg": 1.5, "Win": 1.5, "Alt": 1.3, "Leertaste": 5.4 })
    readonly property var reihen: [
        ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "ß"],
        ["Tab", "Q", "W", "E", "R", "T", "Z", "U", "I", "O", "P", "Ü"],
        ["", "A", "S", "D", "F", "G", "H", "J", "K", "L", "Ö", "Ä"],
        ["Umschalt", "Y", "X", "C", "V", "B", "N", "M"],
        ["Strg", "Win", "Alt", "Leertaste", "←", "↑", "↓", "→"]
    ]

    focus: true
    Keys.onPressed: ereignis => {
        const pfeile = { [Qt.Key_Left]: "←", [Qt.Key_Right]: "→", [Qt.Key_Space]: "Leertaste", [Qt.Key_Tab]: "Tab" };
        const t = Tipps.fuerTaste(pfeile[ereignis.key] || ereignis.text.toUpperCase());
        if (t) {
            trick = t;
            ereignis.accepted = true;
        }
    }

    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
        spacing: 6
        Kirigami.Heading {
            level: 2
            text: "Das kann deine Win-Taste"
        }
        RowLayout {
            Layout.preferredHeight: 36
            spacing: 8
            Repeater {
                model: karte.trick ? karte.trick.tasten : []
                Taste { required property string modelData; text: modelData; schrift: Kirigami.Theme.textColor }
            }
            PC.Label {
                text: karte.trick ? karte.trick.text : "Drücke eine farbige Taste oder zeige mit der Maus darauf."
                font.pixelSize: 16
            }
        }
        Repeater {
            model: karte.reihen
            Row {
                required property var modelData
                required property int index
                spacing: 6
                leftPadding: [30, 0, 0, 0, 0][index]
                Repeater {
                    model: parent.modelData
                    Rectangle {
                        id: taste
                        required property string modelData
                        readonly property var t: Tipps.fuerTaste(modelData)
                        readonly property bool win: modelData === "Win"
                        readonly property bool kann: t !== null && Plasmoid.configuration.gelernt.indexOf(t.id) >= 0
                        width: 66 * (modelData === "" ? 1.8 : karte.breiten[modelData] || 1)
                        height: 54
                        radius: 7
                        opacity: modelData === "" ? 0 : 1
                        color: win ? Kirigami.Theme.highlightColor
                             : t ? Qt.alpha(Kirigami.Theme.highlightColor, karte.trick === t ? .65 : .3) : Qt.alpha(Kirigami.Theme.textColor, .05)
                        border.color: t || win ? Kirigami.Theme.highlightColor : Qt.alpha(Kirigami.Theme.textColor, .2)
                        Accessible.role: Accessible.StaticText
                        Accessible.name: modelData + (t ? ": " + t.name : "")
                        PC.Label {
                            anchors.centerIn: parent
                            text: taste.modelData
                            color: taste.win ? Kirigami.Theme.highlightedTextColor : Kirigami.Theme.textColor
                            opacity: taste.t || taste.win ? 1 : .55
                            font.weight: taste.t || taste.win ? Font.Bold : Font.Normal
                            font.pixelSize: 16
                        }
                        Kirigami.Icon {
                            visible: taste.kann
                            anchors { right: parent.right; top: parent.top; margins: 3 }
                            width: 14; height: 14
                            source: "starred"
                        }
                        HoverHandler { onHoveredChanged: if (hovered && taste.t) karte.trick = taste.t }
                    }
                }
            }
        }
        PC.Label {
            text: "Ein Stern heißt: Das kannst du schon."
            opacity: .75
        }
    }
}
