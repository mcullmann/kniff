import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic

Window {
    id: w
    property var ersteOrte: []
    property int versatz: 0
    property var reiter: []
    property int aktuell: 0
    readonly property var blick: reiter[aktuell] || null
    readonly property bool gross: visibility === Window.Maximized || visibility === Window.FullScreen
    readonly property bool schmal: width < 760
    signal zu()

    title: blick ? blick.titel : "Dateien"
    flags: Qt.Window | Qt.FramelessWindowHint
    color: F.rahmen
    minimumWidth: 480
    minimumHeight: 340

    function neuerReiter(uri, hinten) {
        reiter = reiter.concat([D.blick(uri)]);
        if (!hinten)
            aktuell = reiter.length - 1;
    }
    function schliesseReiter(i) {
        if (reiter.length < 2) { close(); return; }
        const b = reiter[i];
        const neu = i < aktuell || aktuell === reiter.length - 1 ? aktuell - 1 : aktuell;
        reiter = reiter.filter((_, k) => k !== i);
        aktuell = Math.max(0, neu);
        D.schliesse(b);
        inhalt.fokus();
    }
    function wechsle(um) { aktuell = (aktuell + um + reiter.length) % reiter.length; }
    function oeffneEintrag(e, neu) {
        if (e.uri.startsWith("laufwerk:"))
            D.bindeEin(e.uri, blick);
        else if (neu)
            neuerReiter(e.uri, true);
        else
            blick.gehe(e.uri);
    }
    Component.onCompleted: {
        // Einmal setzen, nicht binden: Sonst zöge jede Größenänderung das Fenster wieder in die Mitte.
        width = Math.min(D.werte.fenster[0], Screen.desktopAvailableWidth - 20);
        height = Math.min(D.werte.fenster[1], Screen.desktopAvailableHeight - 20);
        x = Screen.virtualX + Math.max(0, (Screen.desktopAvailableWidth - width) / 2) + versatz * 28;
        y = Screen.virtualY + Math.max(0, (Screen.desktopAvailableHeight - height) / 2 - 20) + versatz * 28;
        for (const o of ersteOrte)
            neuerReiter(o, reiter.length > 0);
    }
    onClosing: {
        if (!gross && height < Screen.desktopAvailableHeight - 90)      // eine angedockte Hälfte ist keine Wunschgröße
            D.setze("fenster", [width, height]);
        for (const b of reiter)
            D.schliesse(b);
        zu();
    }
    onAktuellChanged: inhalt.fokus()
    onActiveChanged: if (active && !(activeFocusItem && activeFocusItem.activeFocus && activeFocusItem !== contentItem)) inhalt.fokus()

    // Der Hintergrund: das Bild des Schreibtischs, stark getönt
    Image {
        anchors.fill: parent
        source: F.d.grund ? "image://datei/grund/" + F.d.grund : ""
        fillMode: Image.PreserveAspectCrop
        smooth: true
    }
    Rectangle { anchors.fill: parent; color: F.rahmen; opacity: F.d.grund ? (F.dunkel ? .80 : .82) : 1 }
    Rectangle {
        width: parent.width; height: 190
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.alpha(F.akzent, F.dunkel ? .16 : .12) }
            GradientStop { position: 1; color: Qt.alpha(F.akzent, 0) }
        }
    }

    // ---- Titelzeile mit Reitern
    Item {
        id: kopf
        width: parent.width; height: 46
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton
            property point ab
            onPressed: m => ab = Qt.point(m.x, m.y)
            onPositionChanged: m => { if (pressed && Math.abs(m.x - ab.x) + Math.abs(m.y - ab.y) > 6) w.startSystemMove(); }
            onDoubleClicked: w.gross ? w.showNormal() : w.showMaximized()
        }
        Row {
            id: reiterreihe
            x: 10; y: 7; spacing: 4
            readonly property real breite: Math.min(214, (kopf.width - 210) / Math.max(1, w.reiter.length) - 4)
            Repeater {
                model: w.reiter
                Rectangle {
                    id: r
                    required property var modelData
                    required property int index
                    readonly property bool an: index === w.aktuell
                    width: reiterreihe.breite; height: 34
                    radius: F.klein + 1
                    color: an ? F.karte : Qt.alpha(F.text, rm.containsMouse || ziel.containsDrag ? .1 : .035)
                    border.width: an ? 1 : 0; border.color: Qt.alpha(F.linie, .9)
                    Behavior on color { ColorAnimation { duration: F.dauer / 2 } }
                    Schatten { visible: r.an; ecke: r.radius; staerke: .6; tief: 1 }
                    Rectangle { visible: r.an; width: 26; height: 3; radius: 1.5; color: F.akzent; anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter } }
                    Z { id: rz; x: 11; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; zeichen: r.modelData && r.modelData.start ? "heim" : r.modelData && r.modelData.papierkorb ? "muell" : "ordner"; farbe: r.an ? F.akzent : F.neben }
                    T { anchors { left: rz.right; leftMargin: 8; right: rx.left; verticalCenter: parent.verticalCenter } text: r.modelData ? r.modelData.titel : ""; color: r.an ? F.text : F.neben; font.weight: r.an ? Font.DemiBold : Font.Normal }
                    MouseArea {
                        id: rm
                        anchors.fill: parent; hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                        onPressed: m => { if (m.button === Qt.LeftButton) w.aktuell = r.index; }
                        onClicked: m => { if (m.button === Qt.MiddleButton) w.schliesseReiter(r.index); }
                        onPositionChanged: m => {
                            if (!(pressedButtons & Qt.LeftButton)) return;
                            const j = Math.max(0, Math.min(w.reiter.length - 1, Math.floor(mapToItem(reiterreihe, m.x, 0).x / (reiterreihe.breite + 4))));
                            if (j !== r.index) {
                                const l = w.reiter.slice(), b = l.splice(r.index, 1)[0];
                                l.splice(j, 0, b);
                                w.reiter = l; w.aktuell = j;
                            }
                        }
                    }
                    Rectangle {
                        id: rx
                        visible: rm.containsMouse || xm.containsMouse || r.an
                        anchors { right: parent.right; rightMargin: 7; verticalCenter: parent.verticalCenter }
                        width: 22; height: 22; radius: F.klein - 1
                        color: Qt.alpha(F.text, xm.containsMouse ? .14 : 0)
                        Z { anchors.centerIn: parent; width: 13; height: 13; zeichen: "zu"; strich: 2; farbe: F.neben }
                        MouseArea { id: xm; anchors.fill: parent; hoverEnabled: true; onClicked: w.schliesseReiter(r.index) }
                    }
                    DropArea {
                        id: ziel
                        anchors.fill: parent
                        onEntered: aufspringen.restart()
                        onExited: aufspringen.stop()
                        onDropped: d => { D.abgelegt(d.urls, r.modelData.uri, Qt.NoModifier); d.accept(Qt.CopyAction); }
                        Timer { id: aufspringen; interval: 600; onTriggered: w.aktuell = r.index }
                    }
                }
            }
            Taster { anchors.verticalCenter: parent.verticalCenter; hoehe: 30; zeichen: "neureiter"; hilfe: "Neuer Reiter (Strg+T)"; onClicked: w.neuerReiter("kniff:start") }
        }
        Row {
            anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
            spacing: 2
            Repeater {
                model: [["klein", "Verkleinern"], [w.gross ? "normal" : "gross", w.gross ? "Wieder kleiner" : "Vergrößern"], ["zu", "Schließen"]]
                Rectangle {
                    required property var modelData
                    required property int index
                    width: 42; height: 32; radius: F.klein
                    color: km.containsMouse ? (index === 2 ? "#c42b1c" : Qt.alpha(F.text, .1)) : "transparent"
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData[1]
                    Z { anchors.centerIn: parent; width: 16; height: 16; zeichen: modelData[0]; farbe: index === 2 && km.containsMouse ? "white" : F.text }
                    MouseArea { id: km; anchors.fill: parent; hoverEnabled: true; onClicked: index === 0 ? w.showMinimized() : index === 2 ? w.close() : w.gross ? w.showNormal() : w.showMaximized() }
                }
            }
        }
    }

    Inhalt {
        id: inhalt
        fenster: w
        blick: w.blick
        anchors { top: kopf.bottom; left: parent.left; right: parent.right; bottom: parent.bottom }
    }

    // ---- Rand: Lichtkante und Griffe zum Ziehen
    Rectangle {
        visible: !w.gross
        anchors.fill: parent
        color: "transparent"; radius: F.d.fensterecke; border.color: F.d.kante
    }
    Rectangle {
        visible: !w.gross && F.d.licht !== ""
        x: F.d.fensterecke; width: parent.width - 2 * x; height: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.alpha(F.d.licht || "white", 0) }
            GradientStop { position: .3; color: Qt.alpha(F.d.licht || "white", F.d.lichtdeckung) }
            GradientStop { position: 1; color: Qt.alpha(F.d.licht || "white", 0) }
        }
    }
    Repeater {
        model: w.gross ? [] : [Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge, Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge, Qt.RightEdge | Qt.BottomEdge]
        MouseArea {
            required property int modelData
            readonly property bool l: modelData & Qt.LeftEdge
            readonly property bool re: modelData & Qt.RightEdge
            readonly property bool o: modelData & Qt.TopEdge
            readonly property bool u: modelData & Qt.BottomEdge
            readonly property bool eck: (l || re) && (o || u)
            width: eck ? 12 : l || re ? 5 : w.width - 24
            height: eck ? 12 : o || u ? 5 : w.height - 24
            x: l ? 0 : re ? w.width - width : 12
            y: o ? 0 : u ? w.height - height : 12
            cursorShape: eck ? (l === o ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor) : l || re ? Qt.SizeHorCursor : Qt.SizeVerCursor
            onPressed: w.startSystemResize(modelData)
        }
    }

    Shortcut { sequence: "Ctrl+T"; onActivated: w.neuerReiter(w.blick.uri) }
    Shortcut { sequence: "Ctrl+W"; onActivated: w.schliesseReiter(w.aktuell) }
    Shortcut { sequence: "Ctrl+N"; onActivated: D.fensterFuer(w.blick.uri) }
    Shortcut { sequences: ["Ctrl+Tab", "Ctrl+PgDown"]; onActivated: w.wechsle(1) }
    Shortcut { sequences: ["Ctrl+Shift+Tab", "Ctrl+Backtab", "Ctrl+PgUp"]; onActivated: w.wechsle(-1) }
    Shortcut { sequences: ["Alt+Left", "Back"]; onActivated: w.blick.zurueck() }
    Shortcut { sequences: ["Alt+Right", "Forward"]; onActivated: w.blick.vor() }
    Shortcut { sequence: "Alt+Up"; onActivated: w.blick.hoch() }
    Shortcut { sequence: "Alt+Home"; onActivated: w.blick.gehe("kniff:start") }
    Shortcut { sequences: ["F5", "Ctrl+R"]; onActivated: w.blick.neuLaden() }
    Shortcut { sequences: ["Ctrl+L", "F4", "Alt+D"]; onActivated: inhalt.tippePfad() }
    Shortcut { sequences: ["Ctrl+F", "F3"]; onActivated: inhalt.sucheAn() }
    Shortcut { sequence: "Ctrl+H"; onActivated: D.setze("versteckte", !D.werte.versteckte) }
    Shortcut { sequence: "Ctrl+1"; onActivated: D.setze("ansicht", "kacheln") }
    Shortcut { sequence: "Ctrl+2"; onActivated: D.setze("ansicht", "liste") }
    Shortcut { sequence: "Ctrl+3"; onActivated: D.setze("ansicht", "galerie") }
    Shortcut { sequence: "Alt+P"; onActivated: D.setze("blick", !D.werte.blick) }
    Shortcut { sequences: ["Ctrl++", "Ctrl+="]; onActivated: D.setze("groesse", Math.min(256, D.werte.groesse + 16)) }
    Shortcut { sequence: "Ctrl+-"; onActivated: D.setze("groesse", Math.max(48, D.werte.groesse - 16)) }
    Shortcut { sequence: "F11"; onActivated: w.gross ? w.showNormal() : w.showMaximized() }
}
