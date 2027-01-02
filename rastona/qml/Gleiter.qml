import QtQuick

// Lässt ein Rechteck weich an seinen neuen Platz wandern. Der Inhalt rechnet sofort mit ziel, nur das Bild folgt mit ist;
// so wird während der Bewegung nichts neu umbrochen.
Item {
    id: gleiter
    property rect ziel
    property bool an: true              // sonst springt es
    property int weit: 1e6              // weitere Wege springen ebenfalls
    property rect von
    property rect nach
    property real t: 1
    readonly property rect ist: t >= 1 ? nach : Qt.rect(misch(von.x, nach.x), misch(von.y, nach.y), misch(von.width, nach.width), misch(von.height, nach.height))
    readonly property bool laeuft: t < 1
    visible: false
    function misch(a, b) { return a + (b - a) * t; }
    function folge() {
        const neu = Qt.rect(ziel.x, ziel.y, ziel.width, ziel.height), alt = Qt.rect(ist.x, ist.y, ist.width, ist.height);
        if (neu === nach && laeuft) return;
        if (!an || Thema.dauer === 0 || alt.width < 1 || Math.abs(neu.x - alt.x) + Math.abs(neu.y - alt.y) > weit) {
            lauf.stop();
            von = nach = neu;
            t = 1;
            return;
        }
        von = alt;
        t = 0;
        nach = neu;
        lauf.restart();
    }
    onZielChanged: folge()
    Component.onCompleted: folge()
    NumberAnimation { id: lauf; target: gleiter; property: "t"; to: 1; duration: Thema.dauer * 1.7; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } }
}
