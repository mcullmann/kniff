import QtQuick
import ".."

// Karten in die richtige Reihenfolge bringen: anklicken, was als Nächstes kommt.
Uebung {
    id: feld
    property int stand: 0
    property int fehler: 0
    property int daneben: -1
    property var reihe: []
    readonly property var schritte: mit.schritte || []
    readonly property int aufgaben: schritte.length
    fertig: schritte.length > 0 && stand === schritte.length
    hinweis: fertig ? "" : daneben >= 0 ? "Das kommt erst später. Was musst du vorher tun?" : ""
    function nimm(i) {
        if (i < stand) return;
        if (i === stand) { stand++; daneben = -1; weiter.restart(); } else { fehler++; daneben = i; }
    }
    function waehle() { for (let i = 0; i < karten.count; i++) if (karten.itemAt(i).modelData >= stand) { karten.itemAt(i).forceActiveFocus(); return; } }
    Timer { id: weiter; interval: 20; onTriggered: if (!feld.fertig) feld.waehle() }
    Component.onCompleted: {
        const r = schritte.map((s, i) => i);
        do { for (let i = r.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [r[i], r[j]] = [r[j], r[i]]; } } while (r.length > 1 && r.every((x, i) => x === i));
        reihe = r;
        weiter.restart();
    }
    Rollfeld {
        id: rolle
        anchors.fill: parent
        Grid {
            id: gitter
            width: rolle.width - 12
            columns: width < 560 ? 1 : width < 860 ? 2 : 3
            spacing: 14
            Repeater {
                id: karten
                model: feld.reihe
                Rectangle {
                    id: karte
                    required property int modelData
                    readonly property var s: feld.schritte[modelData] || ({ text: "", bild: "blatt" })
                    readonly property bool da: modelData < feld.stand
                    width: (gitter.width - (gitter.columns - 1) * 14) / gitter.columns
                    height: Math.max(Anfang.gross ? 128 : 112, wort.implicitHeight + 24)
                    radius: Math.max(12, Thema.ecke)
                    color: da ? Qt.alpha("#4aa96c", .25) : feld.daneben === modelData ? Qt.alpha("#f2a134", .25) : Qt.alpha(Thema.text, maus.containsMouse ? .15 : .07)
                    border.width: activeFocus ? 3 : 1
                    border.color: activeFocus ? Thema.akzent : da ? "#4aa96c" : Qt.alpha(Thema.text, .14)
                    activeFocusOnTab: !da
                    Accessible.role: Accessible.Button
                    Accessible.name: s.text + (da ? ", Schritt " + (modelData + 1) : "")
                    Accessible.onPressAction: feld.nimm(modelData)
                    Keys.onReturnPressed: feld.nimm(modelData)
                    Keys.onEnterPressed: feld.nimm(modelData)
                    Keys.onSpacePressed: feld.nimm(modelData)
                    Rectangle {
                        id: kreis
                        x: 16; anchors.verticalCenter: parent.verticalCenter
                        width: 58; height: 58; radius: 29
                        color: karte.da ? "#4aa96c" : Qt.alpha(Thema.akzent, .2)
                        Bild { visible: !karte.da; anchors.centerIn: parent; width: 30; height: 30; zeichen: karte.s.bild }
                        Satz { visible: karte.da; anchors.centerIn: parent; px: 26; font.weight: Font.Bold; color: "#ffffff"; text: karte.modelData + 1 }
                    }
                    Satz { id: wort; x: 90; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 14; px: 18; font.weight: Font.DemiBold; text: karte.s.text }
                    MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; onClicked: feld.nimm(karte.modelData) }
                }
            }
        }
    }
}
