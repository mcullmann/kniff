import QtQuick
import QtQuick.Window

// Ein Widget in einem eigenen Fenster: immer vor den Programmen oder am Rand angedockt, wo Fenster ihm Platz machen.
Window {
    id: fenster
    required property var model
    required property int index
    readonly property string kennung: model.id
    readonly property alias platz: platz
    property var stapel: null
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | (["ablage"].includes(model.art) ? Qt.WindowDoesNotAcceptFocus : 0)
    title: "Rastona-Widget"
    color: "transparent"
    // Der Fensterverwalter meldet manchmal noch die alte Lage und überschreibt damit die neue; richte() stellt sie wieder her.
    readonly property rect soll: Qt.rect(Math.round(platz.ort.x), Math.round(platz.ort.y), Math.round(platz.ort.width), Math.max(1, Math.round(platz.ort.height)))
    function richte() {
        if (x !== soll.x) x = soll.x;
        if (y !== soll.y) y = soll.y;
        if (width !== soll.width) width = soll.width;
        if (height !== soll.height) height = soll.height;
    }
    onSollChanged: { richte(); if (!platz.zug) nachher.restart(); }
    onXChanged: nachher.restart()
    onYChanged: nachher.restart()
    Component.onCompleted: { richte(); nachher.restart(); }
    // Wie viel vom Bildschirmrand bis zur inneren Kante des Widgets frei bleiben soll
    property string gemeldet: ""
    function melde() {
        const s = K.lage.tisch.find(s => s.name === karte.o.schirm) || K.lage.tisch[K.lage.schirmnr] || K.lage.tisch[0], links = karte.o.ecke[0] === "l", oben = platz.oben;
        const seite = karte.o.ebene !== "platz" ? "" : oben ? "oben" : links ? "links" : "rechts";
        // Beim Einstellen ist es kurz viel höher. Dafür springen die Fenster darunter nicht hin und her.
        if (oben && karte.einstellen && gemeldet === kennung + s.name + seite) return;
        gemeldet = kennung + s.name + seite;
        const dicke = oben ? Math.min(soll.y + soll.height - s.echty, karte.einstellen ? Math.round(s.height * .4) : s.height) : links ? soll.x + soll.width - s.echtx : s.echtx + s.width - soll.x;
        Widgets.platzbedarf(kennung, seite, dicke, { x: s.echtx, y: s.echty, width: s.width, height: s.height });
    }
    Timer { id: nachher; interval: 60; onTriggered: if (!platz.zug) { fenster.richte(); fenster.melde(); } }
    Connections { target: karte; function onEinstellenChanged() { nachher.restart(); } }
    Connections { target: Widgets; function onAufbauGeaendert() { nachher.restart(); } }
    Zeitlauf { id: lauf }
    WidgetKarte {
        id: karte
        model: fenster.model
        index: fenster.index
        width: parent.width
        festhoehe: platz.zug ? platz.ort.height : platz.festhoehe
        zeit: lauf
        spalte: 0
        schreibtisch: true
        halter: platz
        WidgetPlatz { id: platz; karte: karte.selbst; stapel: fenster.stapel }
    }
}
