import QtQuick
import QtQuick.Layouts
import "Tipps.js" as Tipps

// Die ganze Tastatur auf einen Blick. Farbige Tasten tun etwas zusammen mit Win.
FocusScope {
    id: karte
    readonly property int breite: 984
    readonly property int hoehe: spalte.implicitHeight + 28
    property string gewaehlt: ""
    readonly property var liste: Werk.tastenliste
    readonly property var trick: gewaehlt === "" ? null : erklaere(gewaehlt)

    function erklaere(taste) { return Tipps.fuerTaste(taste, Werk.tasten, liste, nr => K.leistenname(nr - 1)); }

    // Jede Reihe ist ein Text, damit eine Übersetzung die Tasten ihres Landes zeigen kann.
    readonly property var reihen: [
        "^ 1 2 3 4 5 6 7 8 9 0 ß".split(" "),
        ["Tab"].concat("Q W E R T Z U I O P Ü".split(" ")),
        [""].concat("A S D F G H J K L Ö Ä".split(" ")),
        ["Umschalt"].concat("Y X C V B N M".split(" ")),
        ["Strg", "Win", "Alt", "Leertaste", "←", "↑", "↓", "→"]
    ]
    // Breite in Tastenbreiten, wo sie von 1 abweicht: je Reihe die ersten Tasten
    readonly property var breiten: [[.6], [1.5], [1.8], [2.2], [1.5, 1.5, 1.3, 5.4]]

    focus: true
    Keys.onPressed: ereignis => {
        const pfeile = { [Qt.Key_Left]: "←", [Qt.Key_Right]: "→", [Qt.Key_Up]: "↑", [Qt.Key_Down]: "↓", [Qt.Key_Space]: "Leertaste", [Qt.Key_Tab]: "Tab",
                         [Qt.Key_Dead_Circumflex]: "^" };
        const taste = pfeile[ereignis.key] || ereignis.text.toUpperCase();
        if (erklaere(taste)) {
            gewaehlt = taste;
            ereignis.accepted = true;
        }
    }

    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
        spacing: 6
        Ueberschrift {
            text: "Das kann deine Win-Taste"
        }
        RowLayout {
            Layout.preferredHeight: 36
            spacing: 8
            // In einer eigenen Reihe: Direkt im RowLayout lagen die Tasten übereinander, wenn die Maus beim Öffnen schon auf einer Taste stand.
            Row {
                visible: karte.trick !== null
                spacing: 8
                Repeater {
                    model: karte.trick ? karte.trick.tasten : []
                    Taste { required property string modelData; text: modelData; schrift: Thema.text }
                }
            }
            Schrift {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: karte.trick ? karte.trick.text : "Drücke eine farbige Taste oder zeige mit der Maus darauf."
                font.pixelSize: 16
            }
        }
        Repeater {
            model: karte.reihen
            Row {
                required property var modelData
                required property int index
                readonly property int reihe: index
                spacing: 6
                leftPadding: 0
                id: zeile
                Repeater {
                    model: zeile.modelData
                    Rectangle {
                        id: taste
                        required property string modelData
                        required property int index
                        readonly property var t: karte.erklaere(modelData)
                        readonly property bool win: modelData === "Win"
                        readonly property bool kann: t !== null && K.gelernt.indexOf(t.id) >= 0
                        width: 66 * (karte.breiten[zeile.reihe][index] || 1)
                        height: 54
                        radius: 7
                        opacity: modelData === "" ? 0 : 1
                        color: win ? Thema.akzent
                             : t ? Qt.alpha(Thema.akzent, karte.gewaehlt === modelData ? .65 : .3) : Qt.alpha(Thema.text, .05)
                        border.color: t || win ? Thema.akzent : Qt.alpha(Thema.text, .2)
                        Accessible.role: Accessible.StaticText
                        Accessible.name: modelData + (t ? ": " + t.name : "")
                        Schrift {
                            anchors.centerIn: parent
                            text: taste.modelData
                            color: taste.win ? Thema.akzenttext : Thema.text
                            opacity: taste.t || taste.win ? 1 : .55
                            font.weight: taste.t || taste.win ? Font.Bold : Font.Normal
                            font.pixelSize: 16
                        }
                        Bild {
                            visible: taste.kann
                            anchors { right: parent.right; top: parent.top; margins: 3 }
                            width: 14; height: 14
                            zeichen: "sternvoll"
                        }
                        HoverHandler { onHoveredChanged: if (hovered && taste.t) karte.gewaehlt = taste.modelData }
                    }
                }
            }
        }
        Schrift {
            text: "Ein Stern heißt: Das kannst du schon."
            opacity: .75
        }
    }
}
