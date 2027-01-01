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
    // Das Fenster einer Klappe kann größer sein als das, was man davon sieht.
    function flaeche(f) { return f === klappe ? Qt.rect(f.innen.x - 24, f.innen.y - 24, f.innen.width + 48, f.innen.height + 48) : Qt.rect(f.x, f.y, f.width, f.height); }
    function trifft(f) { const r = f && flaeche(f); return f !== null && f.visible && platz < r.x + r.width && platz + width > r.x && unten < r.y + r.height && unten + height > r.y; }
    readonly property var davor: trifft(menue) ? flaeche(menue) : trifft(klappe) ? flaeche(klappe) : trifft(neues) ? flaeche(neues) : null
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
