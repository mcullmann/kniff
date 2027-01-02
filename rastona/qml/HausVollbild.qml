import QtQuick
import QtQuick.Window

// Eine Kamera auf dem ganzen Bildschirm. Haus.zeigeGross(Kennung, Bildschirm) öffnet sie, Esc schließt.
Window {
    id: fenster
    readonly property string kennung: Haus.gross
    readonly property QtObject ding: kennung !== "" ? Haus.ding(kennung) : null
    readonly property var d: ding !== null && ding.json !== "" ? JSON.parse(ding.json) : null
    readonly property var alle: JSON.parse(Haus.raeume).kameras || []
    readonly property int nr: alle.indexOf(kennung)
    property bool knoepfe: true             // verschwinden, wenn sich nichts rührt
    title: "Rastona-Kamera"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    color: "black"
    function zu() { Haus.zeigeGross("", ""); }
    function blaettere(um) {
        if (nr < 0 || alle.length < 2) return;
        if (leiste.meins) Haus.auflegen();      // Wer weiterblättert, spricht nicht mehr mit der Kamera davor.
        Haus.zeigeGross(alle[(nr + um + alle.length) % alle.length], "");
    }
    function rege() { knoepfe = true; ruhe.restart(); }
    onKennungChanged: {
        Haus.schaue("vollbild", JSON.stringify(kennung !== "" ? [kennung] : []), JSON.stringify(kennung !== "" ? [kennung] : []), JSON.stringify(kennung !== "" ? [kennung] : []));
        rege();
        if (kennung === "") { visible = false; return; }
        if (visible) return;
        let s = Qt.application.screens[0];
        for (let i = 0; i < Qt.application.screens.length; i++) if (Qt.application.screens[i].name === Haus.grossSchirm) s = Qt.application.screens[i];
        setGeometry(s.virtualX, s.virtualY, s.width, s.height);
        showFullScreen();
        K.holeVor("hausbild");
        flaeche.forceActiveFocus();
    }
    onClosing: zu()
    Timer { id: ruhe; interval: 4000; onTriggered: if (!leiste.meins && !leiste.activeFocus) fenster.knoepfe = false }

    FocusScope {
        id: flaeche
        anchors.fill: parent
        focus: true
        Keys.onPressed: e => {
            fenster.rege();
            e.accepted = true;
            if (e.key === Qt.Key_Escape) fenster.zu();
            else if (e.key === Qt.Key_Left) fenster.blaettere(-1);
            else if (e.key === Qt.Key_Right) fenster.blaettere(1);
            else e.accepted = false;
        }
        HausKamera { anchors.fill: parent; radius: 0; color: "black"; vollbild: false; breit: Math.max(1280, Math.round(fenster.width * Screen.devicePixelRatio)); ding: fenster.ding }
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: fenster.knoepfe ? Qt.ArrowCursor : Qt.BlankCursor
            onPositionChanged: fenster.rege()
            onClicked: fenster.rege()
            onDoubleClicked: fenster.zu()
        }
        Item {
            anchors.fill: parent
            opacity: fenster.knoepfe ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            component Rund: Bildknopf { id: rund; farbe: "white"; groesse: 26; padding: 12; horizontalPadding: 12; implicitHeight: 52; implicitWidth: 52; background: Rectangle { radius: height / 2; color: Qt.rgba(0, 0, 0, rund.hovered ? .8 : .55); border.width: rund.activeFocus ? 2 : 1; border.color: rund.activeFocus ? Thema.akzent : "#59ffffff" } }
            Rectangle {
                anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 20 }
                width: name.width + 36; height: 40; radius: 20
                color: "#99000000"
                Schrift { id: name; anchors.centerIn: parent; width: Math.min(implicitWidth, fenster.width - 260); text: fenster.d ? fenster.d.name : ""; color: "white"; font.pixelSize: 16; font.weight: Font.DemiBold; elide: Text.ElideRight }
            }
            Rund { anchors { right: parent.right; top: parent.top; margins: 20 } bild: "zu"; text: "Schließen (Esc)"; onClicked: fenster.zu() }
            Rund { visible: fenster.alle.length > 1; anchors { left: parent.left; leftMargin: 20; verticalCenter: parent.verticalCenter } bild: "zurueck"; text: "Vorige Kamera"; onClicked: fenster.blaettere(-1) }
            Rund { visible: fenster.alle.length > 1; anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter } bild: "vor"; text: "Nächste Kamera"; onClicked: fenster.blaettere(1) }
            Rectangle { visible: leiste.visible && leiste.meins; anchors { fill: leiste; margins: -16 } radius: 18; color: "#99000000" }
            HausKameraknoepfe {
                id: leiste
                visible: fenster.d !== null && (!!fenster.d.licht || fenster.d.sprechen)
                anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 36 }
                dunkel: true
                kennung: fenster.kennung
                d: fenster.d
            }
        }
    }
}
