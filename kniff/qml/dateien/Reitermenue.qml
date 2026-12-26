import QtQuick
import QtQuick.Window

// Menü der Reiter. Es ist ein eigenes kleines Fenster: Über einem Terminal oder Browser im Reiter läge ein gewöhnliches Menü dahinter.
// Ein Eintrag: {name, zeichen, taste, tu, trenner, titel}
Window {
    id: m
    property var eintraege: []
    property int wahl: -1
    signal zu()
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    color: F.karte
    width: 288
    height: spalte.height + 12
    function zeige(liste, gx, gy) {
        eintraege = liste.filter((e, i) => e && !(e.trenner && !liste.slice(0, i).some(v => v)));
        wahl = -1;
        x = Math.max(Screen.virtualX + 4, Math.min(gx, Screen.virtualX + Screen.width - width - 4));
        y = Math.max(Screen.virtualY + 4, Math.min(gy, Screen.virtualY + Screen.height - height - 4));
        show();
        requestActivate();
        spalte.forceActiveFocus();
    }
    onActiveChanged: if (!active) hide()
    onVisibleChanged: if (!visible) zu()
    function nimm(e) {
        if (!e || !e.tu) return;
        hide();
        Qt.callLater(e.tu);
    }
    function weiter(um) {
        const n = eintraege.length;
        for (let i = 1; i <= n; i++) {
            const j = ((wahl < 0 && um < 0 ? 0 : wahl) + um * i + n * 2) % n;
            if (eintraege[j].tu) { wahl = j; return; }
        }
    }
    Rectangle { anchors.fill: parent; color: "transparent"; border.color: F.linie }
    Column {
        id: spalte
        x: 6; y: 6; width: parent.width - 12
        focus: true
        Keys.onDownPressed: m.weiter(1)
        Keys.onUpPressed: m.weiter(-1)
        Keys.onReturnPressed: m.nimm(m.eintraege[m.wahl])
        Keys.onEnterPressed: m.nimm(m.eintraege[m.wahl])
        Keys.onEscapePressed: m.hide()
        Repeater {
            model: m.eintraege
            Item {
                id: zl
                required property var modelData
                required property int index
                width: spalte.width; height: modelData.trenner ? 9 : modelData.titel ? 26 : 34
                Accessible.role: Accessible.MenuItem
                Accessible.name: modelData.name || ""
                Rectangle { visible: !!zl.modelData.trenner; anchors.verticalCenter: parent.verticalCenter; x: 8; width: parent.width - 16; height: 1; color: F.linie }
                Rectangle { anchors.fill: parent; radius: F.klein; color: m.wahl === zl.index ? F.wahl : "transparent" }
                Z { visible: !!zl.modelData.zeichen; x: 9; anchors.verticalCenter: parent.verticalCenter; zeichen: zl.modelData.zeichen || "" }
                T {
                    anchors { left: parent.left; leftMargin: zl.modelData.titel ? 10 : 38; right: taste.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                    text: zl.modelData.name || ""
                    color: zl.modelData.titel ? F.neben : F.text
                    font.pixelSize: zl.modelData.titel ? 11 : 13
                }
                T { id: taste; anchors { right: parent.right; rightMargin: 11; verticalCenter: parent.verticalCenter } text: zl.modelData.taste || ""; color: F.neben; font.pixelSize: 11 }
                MouseArea { visible: !!zl.modelData.tu; anchors.fill: parent; hoverEnabled: true; onEntered: m.wahl = zl.index; onClicked: m.nimm(zl.modelData) }
            }
        }
    }
}
