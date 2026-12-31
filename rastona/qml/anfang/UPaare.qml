import QtQuick
import ".."

// Bild und Wort finden sich: erst links, dann rechts anklicken.
Uebung {
    id: feld
    property int links: -1
    property var da: []
    property int fehler: 0
    property int daneben: -1
    property var reihe: []
    readonly property var paare: mit.paare || []
    readonly property int aufgaben: paare.length
    readonly property real zeile: Math.min(86, (height - 10 * paare.length) / Math.max(1, paare.length))
    fertig: paare.length > 0 && da.length === paare.length
    hinweis: fertig ? "" : daneben >= 0 ? "Das passt nicht zusammen. Schau dir das Bild noch einmal an." : links < 0 ? "Fang links mit einem Bild an." : "Und jetzt rechts das Wort dazu."
    function rechts(i) {
        if (links < 0 || da.includes(i)) return;
        if (i === links) { da = [...da, i]; links = -1; daneben = -1; weiter.restart(); } else { fehler++; daneben = i; }
    }
    Timer { id: weiter; interval: 20; onTriggered: { const n = feld.paare.findIndex((p, i) => !feld.da.includes(i)); if (n >= 0) bilder.itemAt(n).forceActiveFocus(); } }
    Component.onCompleted: {
        const r = paare.map((p, i) => i);
        do { for (let i = r.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [r[i], r[j]] = [r[j], r[i]]; } } while (r.length > 1 && r.every((x, i) => x === i));
        reihe = r;
        weiter.restart();
    }
    component Kachel: Rectangle {
        id: k
        property int nr: 0
        property bool hell: false
        property bool falsch: false
        readonly property bool weg: feld.da.includes(nr)
        signal nimm()
        height: feld.zeile
        radius: Math.max(10, Thema.ecke)
        color: weg ? Qt.alpha("#4aa96c", .25) : falsch ? Qt.alpha("#f2a134", .3) : hell ? Qt.alpha(Thema.akzent, .35) : Qt.alpha(Thema.text, m.containsMouse ? .15 : .07)
        border.width: activeFocus || hell ? 3 : 1
        border.color: activeFocus || hell ? Thema.akzent : weg ? "#4aa96c" : Qt.alpha(Thema.text, .14)
        activeFocusOnTab: !weg
        Accessible.role: Accessible.Button
        Accessible.onPressAction: nimm()
        Keys.onReturnPressed: nimm()
        Keys.onEnterPressed: nimm()
        Keys.onSpacePressed: nimm()
        MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; onClicked: k.nimm() }
    }
    Column {
        width: parent.width * .36
        spacing: 10
        Repeater {
            id: bilder
            model: feld.paare
            Kachel {
                required property var modelData
                required property int index
                nr: index
                width: parent.width
                hell: feld.links === index
                Accessible.name: "Bild " + (index + 1) + (weg ? ", gefunden: " + modelData.text : "")
                onNimm: if (!weg) { feld.links = index; feld.daneben = -1; }
                Bild { anchors.centerIn: parent; height: parent.height * .66; width: height; zeichen: parent.modelData.bild; farbe: Thema.akzent; strich: 1.4 }
            }
        }
    }
    Canvas {
        id: linien
        x: feld.width * .36; width: feld.width * .2; height: feld.height
        readonly property var malt: [feld.da, feld.reihe, feld.zeile, width]
        onMaltChanged: requestPaint()
        onPaint: {
            const c = getContext("2d");
            c.reset();
            c.lineWidth = 5; c.lineCap = "round"; c.strokeStyle = "#4aa96c";
            for (const i of feld.da) {
                const a = (i + .5) * feld.zeile + i * 10, r = feld.reihe.indexOf(i), z = (r + .5) * feld.zeile + r * 10;
                c.beginPath(); c.moveTo(4, a); c.bezierCurveTo(width / 2, a, width / 2, z, width - 4, z); c.stroke();
            }
        }
    }
    Column {
        x: feld.width * .56
        width: parent.width * .44
        spacing: 10
        Repeater {
            model: feld.reihe
            Kachel {
                required property int modelData
                nr: modelData
                width: parent.width
                falsch: feld.daneben === modelData
                Accessible.name: feld.paare[modelData].text + (weg ? ", gefunden" : "")
                onNimm: feld.rechts(modelData)
                Satz { anchors.centerIn: parent; px: 22; font.weight: Font.DemiBold; text: feld.paare[parent.modelData].text }
            }
        }
    }
}
