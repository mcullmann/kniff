import QtQuick
import QtQuick.Controls.Basic

// Befehlspalette: tippen, was man tun will
Tafel {
    id: p
    property var befehle
    property int wahl: 0
    readonly property var treffer: {
        const w = feld.text.toLowerCase().split(/\s+/).filter(x => x);
        const o = [];
        for (const s of befehle.optionen) for (const x of s.liste)
            if (x.art === "schalter" && (D.werte.bastler || !x.nerd)) o.push({ name: x.name, neben: D.werte[x.k] ? "an" : "aus", zeichen: D.werte[x.k] ? "haken" : "regler",
                    tu: () => D.setze(x.k, !D.werte[x.k]) });
        return befehle.gueltig.filter(x => befehle.geht(x) && x.id !== "palette").concat(o).filter(x => w.every(t => x.name.toLowerCase().includes(t)))
            .map((x, n) => ({ x: x, n: n - (w.length && x.name.toLowerCase().startsWith(w[0]) ? 1000 : 0) })).sort((a, b) => a.n - b.n).map(y => y.x);     // sort() allein behält die Reihenfolge nicht
    }
    function nimm(x) { if (!x) return; danach = x.tu; close(); }
    property var danach: null       // erst wenn alles zu ist; sonst holt sich die Dateiliste die Tasten hinter einem neuen Kasten zurück
    onZu: { const t = danach; danach = null; if (t) Qt.callLater(t); }
    y: Math.min(90, parent ? parent.height * .1 : 90); padding: 10
    width: Math.min(560, parent ? parent.width - 40 : 560)
    height: 70 + Math.min(10, treffer.length) * 38
    onOpened: { feld.text = ""; wahl = 0; feld.forceActiveFocus(); }
    Feld {
        id: feld
        width: parent.width; height: 40; font.pixelSize: 15; placeholderText: "Was möchtest du tun?"
        onTextChanged: p.wahl = 0
        onAccepted: p.nimm(p.treffer[p.wahl])
        Keys.onDownPressed: p.wahl = Math.min(p.treffer.length - 1, p.wahl + 1)
        Keys.onUpPressed: p.wahl = Math.max(0, p.wahl - 1)
    }
    ListView {
        anchors { fill: parent; topMargin: 46 }
        model: p.treffer; currentIndex: p.wahl; clip: true; highlightMoveDuration: 0; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Rollbalken {}
        delegate: Rectangle {
            required property var modelData
            required property int index
            width: ListView.view.width - 8; height: 38; radius: F.klein; color: p.wahl === index ? F.wahl : bm.containsMouse ? F.kartenhauch : "transparent"
            Z { x: 11; anchors.verticalCenter: parent.verticalCenter; zeichen: modelData.zeichen || ""; farbe: F.akzentwort }
            T { x: 41; width: parent.width - 180; anchors.verticalCenter: parent.verticalCenter; text: modelData.name }
            T { anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } text: modelData.neben || (modelData.id ? p.befehle.taste(modelData.id) : ""); color: F.neben; font.pixelSize: 12 }
            MouseArea { id: bm; anchors.fill: parent; hoverEnabled: true; onClicked: p.nimm(modelData) }
        }
    }
}
