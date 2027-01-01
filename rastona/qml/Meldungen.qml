import QtQuick
import QtQuick.Window

// Neue Benachrichtigungen, rechts über der Leiste. Alle zusammen stehen bei der Uhr.
Window {
    id: fenster
    required property var lage
    property var liste: []
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    width: Math.round(360 * Thema.mass) + 48
    height: Math.max(1, spalte.implicitHeight + 48)
    readonly property string ort: R.werte["meldung.ort"]
    // Liegt eine Klappe oder ein Menü an derselben Stelle, rücken die Meldungen daneben.
    property Window klappe: null
    property Window menue: null
    property Window neues: null
    readonly property real platz: ort.endsWith("links") ? lage.frei.x - 10 : ort === "obenmitte" ? lage.frei.x + (lage.frei.width - width) / 2 : lage.frei.x + lage.frei.width - width + 10
    function trifft(f) { return f !== null && f.visible && platz < f.x + f.width && platz + width > f.x && unten < f.y + f.height && unten + height > f.y; }
    readonly property Window davor: trifft(menue) ? menue : trifft(klappe) ? klappe : trifft(neues) ? neues : null
    // Ist daneben kein Platz, stehen sie oben am Bildschirm, statt die Klappe zu verdecken.
    readonly property bool eng: davor !== null && (ort.endsWith("links") ? davor.x + davor.width - 14 + width > lage.frei.x + lage.frei.width + 10 : davor.x - width + 14 < lage.frei.x - 10)
    x: davor === null || eng ? platz : ort.endsWith("links") ? davor.x + davor.width - 14 : Math.max(lage.frei.x - 10, davor.x - width + 14)
    y: eng ? lage.frei.y - 14 : unten
    readonly property real unten: ort.startsWith("oben") || ort === "leiste" && lage.seite === "oben" ? lage.frei.y - 14 : lage.frei.y + lage.frei.height - height + 14
    visible: liste.length > 0
    Connections {
        target: K
        function onNeueMeldung(m) {
            if (K.modus !== "zeit") {
                fenster.liste = [m].concat(fenster.liste.filter(x => x.id !== m.id)).slice(0, R.werte["meldung.zahl"]);
            }
        }
        function onMeldungWeg(id) { fenster.liste = fenster.liste.filter(x => x.id !== id); }
    }
    Column {
        id: spalte
        x: 24; y: 24
        width: parent.width - 48
        spacing: 10
        Repeater {
            model: fenster.liste
            Kasten {
                id: karte
                required property var modelData
                width: spalte.width
                height: Math.ceil((innen.implicitHeight + 24) * Thema.mass)
                Timer {
                    interval: karte.modelData.bleibt ? 60000 : R.werte["meldung.dauer"] * 1000
                    running: !karte.modelData.wichtig && !darauf.hovered
                    onTriggered: fenster.liste = fenster.liste.filter(x => x.id !== karte.modelData.id)
                }
                HoverHandler { id: darauf }
                TapHandler {
                    onTapped: karte.modelData.tun.some(t => t.id === "default") ? K.meldungTun(karte.modelData.id, "default") : K.meldungSchliessen(karte.modelData.id)
                }
                Meldung { id: innen; x: 14 * Thema.mass; y: 12 * Thema.mass; width: parent.width / Thema.mass - 28; scale: Thema.mass; transformOrigin: Item.TopLeft; m: karte.modelData }
            }
        }
    }
}
