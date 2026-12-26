import QtQuick
import QtQuick.Window

// Neue Benachrichtigungen, rechts über der Leiste. Alle zusammen stehen bei der Uhr.
Window {
    id: fenster
    required property var lage
    property var liste: []
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    width: 408
    height: Math.max(1, spalte.implicitHeight + 48)
    readonly property string ort: R.werte["meldung.ort"]
    property Window klappe: null        // Liegt sie an derselben Stelle, rücken die Meldungen daneben.
    readonly property real platz: ort.endsWith("links") ? lage.frei.x - 10 : ort === "obenmitte" ? lage.frei.x + (lage.frei.width - width) / 2 : lage.frei.x + lage.frei.width - width + 10
    readonly property bool verdeckt: klappe !== null && klappe.visible && platz < klappe.x + klappe.width && platz + width > klappe.x && y < klappe.y + klappe.height && y + height > klappe.y
    x: !verdeckt ? platz : ort.endsWith("links") ? klappe.x + klappe.width - 14 : Math.max(lage.frei.x - 10, klappe.x - width + 14)
    y: ort.startsWith("oben") || ort === "leiste" && lage.seite === "oben" ? lage.frei.y - 14 : lage.frei.y + lage.frei.height - height + 14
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
                height: innen.implicitHeight + 24
                Timer {
                    interval: karte.modelData.bleibt ? 60000 : R.werte["meldung.dauer"] * 1000
                    running: !karte.modelData.wichtig && !darauf.hovered
                    onTriggered: fenster.liste = fenster.liste.filter(x => x.id !== karte.modelData.id)
                }
                HoverHandler { id: darauf }
                TapHandler {
                    onTapped: karte.modelData.tun.some(t => t.id === "default") ? K.meldungTun(karte.modelData.id, "default") : K.meldungSchliessen(karte.modelData.id)
                }
                Meldung { id: innen; x: 14; y: 12; width: parent.width - 28; m: karte.modelData }
            }
        }
    }
}
