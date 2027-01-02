import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window

// Kontextmenü für Leiste, Schreibtisch und Infobereich. K.menueGezeigt(menü, x, y) öffnet es.
Window {
    id: fenster
    required property var lage
    property var knopf: () => null      // liefert das Rechteck eines Knopfs der Leiste, neben dem ein Menü aufgehen soll
    // Der Bildschirm, auf dem das Menü verlangt wurde, und was dort nicht die Leiste ist
    readonly property var schirm: { const s = lage.tisch.find(s => ort.x >= s.echtx && ort.x < s.echtx + s.width && ort.y >= s.echty && ort.y < s.echty + s.height); return s ? { x: s.echtx, y: s.echty, width: s.width, height: s.height, frei: s.frei } : lage.schirm; }
    readonly property var frei: schirm.frei || lage.frei
    property var menue: null
    property var pfad: []       // geöffnete Untermenüs
    property int wahl: -1
    property point ort
    property bool warAktiv: false
    property real da: 0                 // 0 bis 1; blendet erst auf, wenn das erste Bild steht (wie in Klappfenster)
    onVisibleChanged: { auftritt.stop(); da = 0; }
    onFrameSwapped: if (visible && da === 0 && !auftritt.running) auftritt.start()
    NumberAnimation { id: auftritt; target: fenster; property: "da"; from: 0; to: 1; duration: Thema.dauer * .7; easing.type: Easing.InOutQuad }
    property bool bleibt: false         // gehört zur offenen Klappe und lässt sie stehen (m.bleibt)
    property bool erledigt: false       // ausgewählt oder mit Esc geschlossen, nicht durch einen Klick daneben
    readonly property var zeilen: {
        let z = menue ? menue.zeilen : [];
        for (const i of pfad) {
            z = z[i].unter;
        }
        const heim = { name: "Zurück", bild: "zurueck", heim: true };
        return !pfad.length ? z : frage ? z.concat([heim]) : [heim].concat(z);
    }
    // Eine Rückfrage vor etwas Endgültigem: Das Menü geht an derselben Stelle auf. Ein Doppelklick darf deshalb nicht gleich
    // „Ja“ treffen; „Zurück“ steht unten, und Klicks zählen erst nach einem Augenblick.
    readonly property bool frage: {
        let z = menue ? menue.zeilen : [], ja = false;
        for (const i of pfad) { ja = z[i].frage === true; z = z[i].unter; }
        return ja;
    }
    onPfadChanged: ruhe.restart()
    Timer { id: ruhe; interval: 700 }
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    color: "transparent"
    title: "Rastona-Menü"
    // Wie bei den Klappen: Der Fensterverwalter meldet manchmal noch die alte Lage und überschreibt damit die neue.
    // Deshalb gilt "soll", und richte() stellt es wieder her.
    readonly property rect soll: {
        const f = frei, b = Math.ceil((spalte.implicitWidth + 12) * Thema.mass) + 48, h = Math.ceil(Math.min((spalte.implicitHeight + 12) * Thema.mass, f.height - 8)) + 48;
        const oben = ort.y + h - 48 > f.y + f.height ? Math.min(ort.y, f.y + f.height) - h + 48 : ort.y;
        return Qt.rect(Math.round(Math.max(f.x, Math.min(ort.x, f.x + f.width - b + 48))) - 24, Math.round(Math.max(f.y, oben)) - 24, b, h);
    }
    function richte() {
        if (x !== soll.x) x = soll.x;
        if (y !== soll.y) y = soll.y;
        if (width !== soll.width) width = soll.width;
        if (height !== soll.height) height = soll.height;
    }
    onSollChanged: { richte(); nachher.restart(); }
    onXChanged: nachher.restart()
    onYChanged: nachher.restart()
    onWidthChanged: nachher.restart()
    onHeightChanged: nachher.restart()
    Timer { id: nachher; interval: 30; onTriggered: fenster.richte() }
    onActiveChanged: {
        if (active) {
            warAktiv = true;
        } else if (warAktiv) {
            zu();
        }
    }
    Connections {
        target: K
        function onMenueGezeigt(m, x, y) {
            fenster.bleibt = m.bleibt === true;
            fenster.erledigt = false;
            if (!fenster.bleibt) K.klappe_zu();
            fenster.warAktiv = false;
            fenster.pfad = [];
            fenster.wahl = -1;
            fenster.menue = m;
            const k = m.bei ? fenster.knopf(m.bei) : null;
            fenster.ort = k ? Qt.point(k.x, k.y) : Qt.point(x, y);
            fenster.richte();
            fenster.visible = true;
            nachher.restart();
            K.holeVor("menue");
        }
        function onOffenGeaendert() { if (K.modus !== "") fenster.zu(); }
    }
    function zu() {
        if (!visible) return;
        Widgets.verklinge(fenster);
        visible = false;
    }
    function nimm(i) {
        const z = zeilen[i];
        if (!z || z.trenner || z.aktiv === false || frage && ruhe.running) {
            return;
        }
        if (z.heim) {
            pfad = pfad.slice(0, -1);
        } else if (z.unter && z.unter.length) {
            pfad = pfad.concat([pfad.length && !frage ? i - 1 : i]);
        } else {
            erledigt = true;
            zu();
            if (menue.art === "info") {
                K.infoMenue(menue.id, menue.pfad, z.nr);
            } else if (typeof z.tun === "function") {
                z.tun();
            } else {
                K.tue(z.tun);
            }
        }
    }
    Kasten {
        anchors.fill: parent
        anchors.margins: 24
        ecke: Math.min(Thema.radius, 9)
        focus: true
        opacity: Math.max(.004, fenster.da)
        Keys.onEscapePressed: { fenster.erledigt = true; fenster.zu(); }
        Keys.onDownPressed: weiter(1)
        Keys.onUpPressed: weiter(-1)
        Keys.onReturnPressed: fenster.nimm(fenster.wahl)
        function weiter(s) {
            const n = fenster.zeilen.length;
            for (let i = 0, w = fenster.wahl; i < n; ++i) {
                w = (w + s + n) % n;
                if (!fenster.zeilen[w].trenner) { fenster.wahl = w; return; }
            }
        }
        ColumnLayout {
            id: spalte
            x: 6 * Thema.mass; y: x
            width: parent.width / Thema.mass - 12
            height: parent.height / Thema.mass - 12
            scale: Thema.mass
            transformOrigin: Item.TopLeft
            spacing: 0
            Repeater {
                model: fenster.zeilen
                Item {
                    id: zeile
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    implicitWidth: modelData.trenner ? 40 : Math.max(200, Math.min(wort.implicitWidth + 74, 380))
                    implicitHeight: modelData.trenner ? 9 : 34
                    Rectangle {
                        visible: !!zeile.modelData.trenner
                        y: 4; width: parent.width; height: 1
                        color: Qt.alpha(Thema.text, .2)
                    }
                    Rectangle {
                        visible: !zeile.modelData.trenner
                        anchors.fill: parent
                        radius: Thema.ecke
                        color: Qt.alpha(Thema.akzent, fenster.wahl === zeile.index && zeile.modelData.aktiv !== false ? .3 : 0)
                        Behavior on color { ColorAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
                        opacity: zeile.modelData.aktiv === false ? .45 : 1
                        Accessible.role: Accessible.MenuItem
                        Accessible.name: zeile.modelData.name || ""
                        Accessible.onPressAction: fenster.nimm(zeile.index)
                        Bild {
                            x: 9; anchors.verticalCenter: parent.verticalCenter
                            width: 18; height: 18
                            visible: zeichen !== "" || symbol !== ""
                            zeichen: zeile.modelData.haken ? "haken" : fenster.menue && fenster.menue.art === "info" && !zeile.modelData.heim ? "" : zeile.modelData.bild || ""
                            symbol: zeichen === "" && fenster.menue && fenster.menue.art === "info" ? zeile.modelData.bild || "" : zeile.modelData.symbol || ""
                        }
                        Schrift {
                            id: wort
                            anchors { left: parent.left; leftMargin: 37; right: parent.right; rightMargin: 26; verticalCenter: parent.verticalCenter }
                            text: zeile.modelData.name || ""
                            elide: Text.ElideRight
                        }
                        Bild {
                            visible: !!(zeile.modelData.unter && zeile.modelData.unter.length)
                            anchors { right: parent.right; rightMargin: 7; verticalCenter: parent.verticalCenter }
                            width: 13; height: 13; zeichen: "vor"
                        }
                    }
                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        onEntered: fenster.wahl = zeile.index
                        onClicked: fenster.nimm(zeile.index)
                    }
                }
            }
        }
    }
}
