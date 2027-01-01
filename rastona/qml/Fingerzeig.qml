import QtQuick
import QtQuick.Window

// Leuchtender Rahmen um etwas, das die „Ersten Schritte“ gerade erklären. Vier schmale Fenster statt eines großen:
// So liegt auch ohne Durchsichtigkeit nichts über dem, was man anklicken soll.
Instantiator {
    id: rahmen
    property var ort: null      // Rechteck auf dem Bildschirm oder null
    readonly property int dick: 6
    property color farbe: "#ff8a4c"
    readonly property bool da: ort !== null && ort.width > 0
    model: 4        // Die Fenster bleiben da: Entfernte ließen manchmal einen Rest in der Ecke stehen.
    property Item takt: Item {
        SequentialAnimation {
            running: rahmen.da && Thema.dauer > 0
            loops: 40       // danach leuchtet er ruhig weiter, statt den Bildschirm ohne Ende neu zu zeichnen
            ColorAnimation { target: rahmen; property: "farbe"; to: "#ffd9a0"; duration: 650 }
            ColorAnimation { target: rahmen; property: "farbe"; to: "#ff8a4c"; duration: 650 }
        }
    }
    delegate: Window {
        required property int index
        readonly property var r: rahmen.ort || Qt.rect(-20, -20, 1, 1)
        title: "Rastona-Fingerzeig"
        flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
        color: rahmen.farbe
        x: index === 1 ? r.x + r.width - rahmen.dick : r.x
        y: index === 3 ? r.y + r.height - rahmen.dick : r.y
        width: index < 2 ? rahmen.dick : r.width
        height: index < 2 ? r.height : rahmen.dick
        visible: rahmen.da
    }
}
