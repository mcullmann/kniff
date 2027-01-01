import QtQuick

// Anfassen und ziehen: überall zum Verschieben ("lrou"), an einer Kante ("r") oder Ecke ("ru") für die Größe. Rechtsklick öffnet das Menü.
MouseArea {
    id: griffe
    required property var karte
    required property var halter
    readonly property bool fest: Widgets.allgemein.festgestellt
    property string seiten: "lrou"
    property point start
    property bool los: false
    cursorShape: fest ? Qt.ArrowCursor : seiten === "lrou" ? (los ? Qt.ClosedHandCursor : Qt.ArrowCursor)
        : seiten.length === 1 ? (seiten === "l" || seiten === "r" ? Qt.SizeHorCursor : Qt.SizeVerCursor) : seiten === "lo" || seiten === "ru" ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor
    acceptedButtons: Qt.LeftButton | Qt.RightButton
    preventStealing: true
    onPressed: e => { K.klappe_zu(); start = K.mausort(); los = false; }
    onPositionChanged: e => {
        if (griffe.fest || !(e.buttons & Qt.LeftButton)) return;
        const p = K.mausort();
        if (!los && Math.abs(p.x - start.x) + Math.abs(p.y - start.y) < 6) return;
        if (!los) griffe.halter.fassAn(seiten);
        los = true;
        griffe.halter.zieh(p.x - start.x, p.y - start.y, p, e.modifiers & Qt.AltModifier);
    }
    onReleased: { if (los) griffe.halter.lassLos(); los = false; }
    onCanceled: { if (los) griffe.halter.lassLos(); los = false; }
    onClicked: e => { if (e.button === Qt.RightButton) griffe.karte.menue(); }
    // Ein Doppelklick auf eine Kante gibt ihr die Größe von allein zurück.
    onDoubleClicked: e => { if (seiten !== "lrou" && !griffe.fest) Widgets.lege(griffe.karte.kennung, { kbreite: seiten.match(/[lr]/) ? 0 : griffe.karte.o.kbreite, khoehe: seiten.match(/[ou]/) ? 0 : griffe.karte.o.khoehe }); }
}
