import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window

// Kontextmenü für Leiste, Schreibtisch und Infobereich. K.menueGezeigt(menü, x, y) öffnet es.
Window {
    id: fenster
    required property var lage
    property var menue: null
    property var pfad: []       // geöffnete Untermenüs
    property int wahl: -1
    property point ort
    property bool warAktiv: false
    readonly property var zeilen: {
        let z = menue ? menue.zeilen : [];
        for (const i of pfad) {
            z = z[i].unter;
        }
        return pfad.length ? [{ name: "Zurück", bild: "zurueck", heim: true }].concat(z) : z;
    }
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    color: "transparent"
    title: "Kniff-Menü"
    width: spalte.implicitWidth + 60
    height: Math.min(spalte.implicitHeight, lage.schirm.height - 20) + 60
    x: Math.max(lage.schirm.x, Math.min(ort.x, lage.schirm.x + lage.schirm.width - width + 48)) - 24
    y: Math.max(lage.schirm.y, ort.y + height - 48 > lage.frei.y + lage.frei.height ? Math.min(ort.y, lage.frei.y + lage.frei.height) - height + 48 : ort.y) - 24
    onActiveChanged: {
        if (active) {
            warAktiv = true;
        } else if (warAktiv) {
            visible = false;
        }
    }
    Connections {
        target: K
        function onMenueGezeigt(m, x, y) {
            K.klappe_zu();
            fenster.warAktiv = false;
            fenster.pfad = [];
            fenster.wahl = -1;
            fenster.menue = m;
            fenster.ort = Qt.point(x, y);
            fenster.visible = true;
            K.holeVor("menue");
        }
        function onOffenGeaendert() { if (K.modus !== "") fenster.visible = false; }
    }
    function nimm(i) {
        const z = zeilen[i];
        if (!z || z.trenner || z.aktiv === false) {
            return;
        }
        if (z.heim) {
            pfad = pfad.slice(0, -1);
        } else if (z.unter && z.unter.length) {
            pfad = pfad.concat([pfad.length ? i - 1 : i]);
        } else {
            visible = false;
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
        Keys.onEscapePressed: fenster.visible = false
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
            anchors { fill: parent; margins: 6 }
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
