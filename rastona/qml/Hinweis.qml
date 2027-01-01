import QtQuick
import QtQuick.Window

// Kleiner Hinweis neben der Leiste, sobald die Maus kurz stehen bleibt.
Item {
    id: hinweis
    required property Item wo
    property int ueber: 0           // zusätzlicher Abstand, wenn der Knopf über die Leiste hinauswächst
    property bool zeigen: false
    property string text: ""
    Timer {
        interval: 550
        running: hinweis.zeigen && K.skin.werte.hinweise && !hinweis.still && hinweis.text !== ""
        onTriggered: lader.active = true
    }
    onZeigenChanged: if (!zeigen) { lader.active = false; if (!nachlauf.running) still = false; }
    property bool still: false      // Nach einem Rechtsklick gehört der Platz dem Menü.
    // Das Menü kann erscheinen, bevor die Maustaste als losgelassen gilt; „zeigen“ ist dann noch falsch und wird gleich darauf wahr.
    Connections { target: K; function onMenueGezeigt() { hinweis.still = true; lader.active = false; nachlauf.restart(); } }
    Timer { id: nachlauf; interval: 300; onTriggered: if (!hinweis.zeigen) hinweis.still = false }
    Loader {
        id: lader
        active: false
        sourceComponent: Window {
            id: fenster
            readonly property point p: hinweis.wo.mapToGlobal(0, 0)
            readonly property var l: K.leisteBei(p.x + hinweis.wo.width / 2, p.y + hinweis.wo.height / 2)
            flags: Qt.ToolTip | Qt.FramelessWindowHint | Qt.BypassWindowManagerHint | Qt.WindowTransparentForInput
            color: "transparent"
            width: wort.width + 24 + 48
            height: wort.height + 16 + 48
            x: l.seite === "links" ? l.frei.x - 18 + hinweis.ueber : l.seite === "rechts" ? l.frei.x + l.frei.width - width + 18 - hinweis.ueber
               : Math.max(l.schirm.x - 18, Math.min(p.x + (hinweis.wo.width - width) / 2, l.schirm.x + l.schirm.width - width + 18))
            y: l.seite === "unten" ? l.frei.y + l.frei.height - height + 20 - hinweis.ueber : l.seite === "oben" ? l.frei.y - 20 + hinweis.ueber
               : Math.max(l.schirm.y - 18, Math.min(p.y + (hinweis.wo.height - height) / 2, l.schirm.y + l.schirm.height - height + 18))
            visible: true
            Kasten {
                anchors.fill: parent
                anchors.margins: 24
                ecke: Math.min(Thema.radius, 7)
                Schrift {
                    id: wort
                    anchors.centerIn: parent
                    width: Math.min(implicitWidth, 420 * Thema.mass)
                    text: hinweis.text
                    font.pixelSize: Math.round(13 * Thema.mass)
                    elide: Text.ElideRight
                    maximumLineCount: 8
                }
            }
        }
    }
}
