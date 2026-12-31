import QtQuick
import ".."

// Eine Lage, eine Frage, mehrere Antworten, davon eine gute. Nach jeder Wahl steht da, warum. Wer danebenliegt, wählt noch einmal.
// Angaben in „mit“: faelle [{ frage, lage, von, sagt, schrift, weil, antworten [{ text, gut, weil }] }], dazu wahlweise schild und schrift.
// Bedienung: Maus, Tab und Pfeile mit Eingabe- oder Leertaste, oder gleich die Taste A, B oder C. „von“ und „sagt“ zeigen eine Sprechblase, „schrift“: "adresse" setzt die Antworten in fester Breite. Die Reihenfolge der Antworten wird gemischt.
Uebung {
    id: feld
    property int nr: 0
    property int fehler: 0                  // falsche Versuche über alle Fragen
    readonly property int aufgaben: faelle.length
    property var falsch: []                 // schon versuchte falsche Antworten dieser Frage (Plätze in fall.antworten)
    property int wahl: -1                   // zuletzt gewählte Antwort
    property var reihe: []                  // gemischte Plätze der Antworten dieser Frage
    readonly property var faelle: mit.faelle || []
    readonly property var fall: faelle[Math.min(nr, faelle.length - 1)] || ({ frage: "", antworten: [] })
    readonly property bool richtig: wahl >= 0 && fall.antworten[wahl].gut === true
    readonly property bool letzter: nr >= faelle.length - 1
    readonly property bool fest: (fall.schrift !== undefined ? fall.schrift : mit.schrift) === "adresse"
    fertig: letzter && richtig
    hinweis: fertig ? (fehler === 0 && aufgaben > 1 ? "Alles auf Anhieb richtig!" : "") : ""

    function mische() {
        const r = fall.antworten.map((a, i) => i);
        for (let i = r.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [r[i], r[j]] = [r[j], r[i]];
        }
        reihe = r;
    }
    function nimm(i) {
        if (richtig || falsch.includes(i)) return;
        wahl = i;
        if (!fall.antworten[i].gut) { fehler++; falsch = [...falsch, i]; }
        rolle.contentItem.contentY = Math.max(0, rolle.contentHeight - rolle.height);
    }
    function weiter() { falsch = []; wahl = -1; nr++; mische(); rolle.contentItem.contentY = 0; erste.restart(); }
    function waehle() { for (let i = 0; i < knoepfe.count; i++) if (knoepfe.itemAt(i) && knoepfe.itemAt(i).frei) { knoepfe.itemAt(i).forceActiveFocus(); return; } }
    Component.onCompleted: { mische(); erste.restart(); }
    // Die Buchstaben vor den Antworten sind auch Tasten.
    Keys.onPressed: event => {
        const i = [Qt.Key_A, Qt.Key_B, Qt.Key_C, Qt.Key_D].indexOf(event.key);
        if (i >= 0 && i < reihe.length && !event.modifiers) { nimm(reihe[i]); event.accepted = true; }
    }
    onRichtigChanged: if (richtig && !letzter) naechste.forceActiveFocus()
    Timer { id: erste; interval: 80; onTriggered: feld.waehle() }

    Rollfeld {
        id: rolle
        anchors.fill: parent
        Column {
            width: rolle.width - 12
            spacing: 12

            Row {
                width: parent.width
                spacing: 10
                Rectangle {
                    visible: !!feld.mit.schild
                    width: schild.implicitWidth + 20; height: schild.implicitHeight + 8; radius: height / 2
                    color: Qt.alpha(Thema.akzent, .2)
                    Satz { id: schild; anchors.centerIn: parent; px: 14; font.weight: Font.DemiBold; wrapMode: Text.NoWrap; text: feld.mit.schild || "" }
                }
                Satz { visible: feld.aufgaben > 1; anchors.verticalCenter: parent.verticalCenter; px: 15; color: Thema.neben; wrapMode: Text.NoWrap; text: "Frage " + (feld.nr + 1) + " von " + feld.aufgaben }
            }

            // Was jemand schreibt oder was irgendwo steht
            Flaeche {
                visible: !!feld.fall.sagt
                width: Math.min(parent.width, 720)
                height: blase.height + 28
                Accessible.role: Accessible.StaticText
                Accessible.name: (feld.fall.von || "") + ": " + (feld.fall.sagt || "")
                Column {
                    id: blase
                    x: 20; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 40
                    spacing: 4
                    Row {
                        spacing: 8
                        Bild { width: 20; height: 20; zeichen: "blase"; farbe: Thema.akzent }
                        Satz { px: 15; font.weight: Font.Bold; color: Thema.akzent; wrapMode: Text.NoWrap; text: feld.fall.von || "" }
                    }
                    Satz { width: parent.width; px: 19; text: feld.fall.sagt || "" }
                }
            }
            Satz { visible: !!feld.fall.lage; width: parent.width; px: 18; text: feld.fall.lage || "" }
            Satz { width: parent.width; px: 21; font.weight: Font.Bold; text: feld.fall.frage; Accessible.role: Accessible.Heading; Accessible.name: text }

            Repeater {
                id: knoepfe
                model: feld.reihe
                Rectangle {
                    id: knopf
                    required property int modelData
                    required property int index
                    readonly property var a: feld.fall.antworten[modelData] || ({ text: "" })
                    readonly property bool daneben: feld.falsch.includes(modelData)
                    readonly property bool treffer: feld.richtig && feld.wahl === modelData
                    readonly property bool frei: !feld.richtig && !daneben
                    width: parent.width
                    height: wort.height + 26
                    radius: Math.max(10, Thema.ecke)
                    color: treffer ? Qt.alpha("#4aa96c", .3) : daneben ? Qt.alpha("#f2a134", .16) : Qt.alpha(Thema.text, maus.containsMouse && frei ? .16 : .08)
                    border.width: activeFocus ? 3 : treffer ? 2 : 1
                    border.color: activeFocus ? Thema.akzent : treffer ? "#4aa96c" : Qt.alpha(Thema.text, .12)
                    opacity: feld.richtig && !treffer ? .55 : 1
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: a.text + (treffer ? ", richtig" : daneben ? ", das war es nicht" : "")
                    Accessible.onPressAction: feld.nimm(modelData)
                    Keys.onReturnPressed: feld.nimm(modelData)
                    Keys.onEnterPressed: feld.nimm(modelData)
                    Keys.onSpacePressed: feld.nimm(modelData)
                    Keys.onDownPressed: nextItemInFocusChain(true).forceActiveFocus()
                    Keys.onUpPressed: nextItemInFocusChain(false).forceActiveFocus()
                    Rectangle {
                        id: punkt
                        x: 14; anchors.verticalCenter: parent.verticalCenter
                        width: 30; height: 30; radius: 15
                        color: knopf.treffer ? "#4aa96c" : knopf.daneben ? "#f2a134" : Qt.alpha(Thema.akzent, .25)
                        Bild { visible: knopf.treffer || knopf.daneben; anchors.centerIn: parent; width: 18; height: 18; zeichen: knopf.treffer ? "haken" : "zu"; farbe: "#ffffff"; strich: 2.4 }
                        Satz { visible: !knopf.treffer && !knopf.daneben; anchors.centerIn: parent; px: 15; font.weight: Font.Bold; text: String.fromCharCode(65 + knopf.index) }
                    }
                    Satz {
                        id: wort
                        x: 58; anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 74
                        px: feld.fest ? 18 : 19
                        font.family: feld.fest ? "monospace" : Thema.schriftart
                        wrapMode: feld.fest ? Text.WrapAnywhere : Text.WordWrap
                        text: knopf.a.text
                    }
                    MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; enabled: knopf.frei; cursorShape: Qt.PointingHandCursor; onClicked: { knopf.forceActiveFocus(); feld.nimm(knopf.modelData); } }
                }
            }

            Flaeche {
                visible: feld.wahl >= 0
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
                    Satz { id: kopf; px: 20; font.weight: Font.Bold; text: feld.richtig ? "Richtig!" : "Noch nicht ganz. Probier eine andere Antwort." }
                    Satz { id: grund; visible: text !== ""; width: parent.width; px: 17; text: feld.wahl >= 0 ? (feld.fall.antworten[feld.wahl].weil || (feld.richtig ? feld.fall.weil : "") || "") : "" }
                }
            }
            Taster { id: naechste; visible: feld.richtig && !feld.letzter; betont: true; bild: "vor"; text: "Nächste Frage"; onClicked: feld.weiter() }
            Item { width: 1; height: 4 }
        }
    }
    Mehrunten { ziel: rolle }
}
