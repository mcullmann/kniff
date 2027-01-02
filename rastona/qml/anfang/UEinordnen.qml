import QtQuick
import ".."

// Karten nacheinander in einen von zwei oder drei Kästen legen. Nach jeder Karte steht da, warum sie dorthin gehört.
// Angaben in „mit“: kaesten [{ id, name, bild }], karten [{ text, bild, ziel, weil }], wahlweise schrift ("adresse" = feste Breite).
Uebung {
    id: feld
    property int nr: 0
    property int fehler: 0
    property string wahl: ""                // Kennung des zuletzt gewählten Kastens
    property var drin: ({})                 // Kennung des Kastens -> Zahl der Karten darin
    readonly property var kaesten: mit.kaesten || []
    readonly property var karten: mit.karten || []
    readonly property int aufgaben: karten.length
    readonly property var karte: karten[Math.min(nr, karten.length - 1)] || ({ text: "", ziel: "", weil: "" })
    readonly property bool richtig: wahl !== "" && wahl === karte.ziel
    readonly property bool letzte: nr >= karten.length - 1
    readonly property bool fest: mit.schrift === "adresse"
    fertig: letzte && richtig
    hinweis: fertig ? (fehler === 0 ? "Alles auf Anhieb richtig!" : "") : ""

    function nimm(id) {
        if (richtig) return;
        wahl = id;
        if (id === karte.ziel) drin = Object.assign({}, drin, { [id]: (drin[id] || 0) + 1 });
        else fehler++;
    }
    function weiter() { wahl = ""; nr++; erste.restart(); }
    onRichtigChanged: if (richtig && !letzte) naechste.forceActiveFocus()
    Timer { id: erste; interval: 80; running: true; onTriggered: if (faecher.count && faecher.itemAt(0)) faecher.itemAt(0).forceActiveFocus() }

    Rollfeld {
        id: rolle
        anchors.fill: parent
        Column {
            width: rolle.width - 12
            spacing: 12
            Satz { px: 15; color: Thema.neben; text: "Karte " + (feld.nr + 1) + " von " + feld.aufgaben }

            // Die Karte, um die es gerade geht
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.min(parent.width, 560)
                height: Math.max(86, wort.height + 36)
                radius: 12
                color: Qt.alpha(Thema.akzent, .14)
                border.width: 2
                border.color: Qt.alpha(Thema.akzent, .7)
                Accessible.role: Accessible.StaticText
                Accessible.name: feld.karte.text
                Bild { id: bildchen; visible: !!feld.karte.bild; x: 20; anchors.verticalCenter: parent.verticalCenter; width: 44; height: 44; zeichen: feld.karte.bild || "blatt"; farbe: Thema.akzent }
                Satz {
                    id: wort
                    x: bildchen.visible ? 82 : 22; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - x - 22
                    horizontalAlignment: bildchen.visible ? Text.AlignLeft : Text.AlignHCenter
                    px: 23; font.weight: Font.Bold
                    font.family: feld.fest ? "monospace" : Thema.schriftart
                    wrapMode: feld.fest ? Text.WrapAnywhere : Text.WordWrap
                    text: feld.karte.text
                }
            }

            // Die Kästen
            Row {
                id: reihe
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 12
                Repeater {
                    id: faecher
                    model: feld.kaesten
                    Rectangle {
                        id: fach
                        required property var modelData
                        readonly property int zahl: feld.drin[modelData.id] || 0
                        readonly property bool hier: feld.richtig && feld.wahl === modelData.id
                        readonly property bool daneben: !feld.richtig && feld.wahl === modelData.id
                        width: Math.min(250, (rolle.width - 12 - (feld.kaesten.length - 1) * 14) / Math.max(1, feld.kaesten.length))
                        height: Anfang.gross ? 144 : 124
                        radius: 12
                        color: hier ? Qt.alpha("#4aa96c", .3) : daneben ? Qt.alpha("#f2a134", .2) : Qt.alpha(Thema.text, maus.containsMouse && !feld.richtig ? .16 : .07)
                        border.width: activeFocus ? 3 : 2
                        border.color: activeFocus ? Thema.akzent : hier ? "#4aa96c" : Qt.alpha(Thema.text, .2)
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: "In den Kasten: " + modelData.name
                        Accessible.onPressAction: feld.nimm(modelData.id)
                        Keys.onReturnPressed: feld.nimm(modelData.id)
                        Keys.onEnterPressed: feld.nimm(modelData.id)
                        Keys.onSpacePressed: feld.nimm(modelData.id)
                        Keys.onRightPressed: nextItemInFocusChain(true).forceActiveFocus()
                        Keys.onLeftPressed: nextItemInFocusChain(false).forceActiveFocus()
                        Column {
                            anchors.centerIn: parent
                            width: parent.width - 16
                            spacing: 2
                            Bild { anchors.horizontalCenter: parent.horizontalCenter; width: 44; height: 44; zeichen: fach.modelData.bild || "ordner"; farbe: Thema.akzent }
                            Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 19; font.weight: Font.Bold; text: fach.modelData.name }
                            Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 14; color: Thema.neben; text: fach.zahl === 0 ? "noch leer" : fach.zahl === 1 ? "1 Karte" : fach.zahl + " Karten" }
                        }
                        MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; enabled: !feld.richtig; cursorShape: Qt.PointingHandCursor; onClicked: { fach.forceActiveFocus(); feld.nimm(fach.modelData.id); } }
                    }
                }
            }

            Flaeche {
                visible: feld.wahl !== ""
                width: parent.width
                height: urteil.height + 28
                color: Qt.alpha(feld.richtig ? "#4aa96c" : "#f2a134", .22)
                Accessible.role: Accessible.StaticText
                Accessible.name: kopf.text + " " + grund.text
                Column {
                    id: urteil
                    x: 20; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 40
                    spacing: 4
                    Satz { id: kopf; px: 20; font.weight: Font.Bold; text: feld.richtig ? "Richtig!" : "Überleg noch einmal. Probier den anderen Kasten." }
                    Satz { id: grund; visible: feld.richtig; width: parent.width; px: 17; text: feld.karte.weil || "" }
                }
            }
            Taster { id: naechste; visible: feld.richtig && !feld.letzte; betont: true; bild: "vor"; text: "Nächste Karte"; onClicked: feld.weiter() }
            Item { width: 1; height: 4 }
        }
    }
    Mehrunten { ziel: rolle }
}
