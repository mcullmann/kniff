import QtQuick
import ".."

// Funki läuft genau die Befehle ab, die in der Reihe liegen. Karte: K Katze, F Fisch, # Hecke, . Weg.
// Mit „schleife“ gibt es zusätzlich den runden Pfeil: Er macht alles davor noch einmal, bis Funki am Ziel ist.
Uebung {
    id: feld
    readonly property var karte: mit.karte || ["KF"]
    readonly property int hoechstens: mit.hoechstens || 10
    readonly property int spalten: karte[0].length
    readonly property int zeilen: karte.length
    readonly property point start: suche("K")
    readonly property point ziel: suche("F")
    property var befehle: []
    property int stelle: -1             // Befehl, der gerade läuft
    property int kaputt: -1             // Befehl, der in die Hecke führte
    property int runden: 0
    property point ort: start
    property int fehler: 0
    property string sagt: ""
    readonly property bool laeuft: takt.running
    readonly property real mass: Math.min((width * .52) / spalten, height / zeilen, 110)
    readonly property var wohin: ({ hoch: [0, -1], runter: [0, 1], zurueck: [-1, 0], vor: [1, 0] })
    readonly property var worte: ({ hoch: "Nach oben", runter: "Nach unten", zurueck: "Nach links", vor: "Nach rechts", neustart: "Alles noch einmal" })
    hinweis: fertig ? "" : sagt
    function suche(z) { for (let y = 0; y < karte.length; y++) { const x = karte[y].indexOf(z); if (x >= 0) return Qt.point(x, y); } return Qt.point(0, 0); }
    function dazu(b) {
        if (laeuft || fertig) return;
        if (kaputt >= 0 || ort !== start) { kaputt = -1; ort = start; }
        if (befehle.length >= hoechstens) { sagt = "Mehr Befehle passen nicht. Lösch einen oder drück auf „Los“."; return; }
        if (befehle.length && befehle[befehle.length - 1] === "neustart") { sagt = "Der runde Pfeil kommt immer zuletzt."; return; }
        if (b === "neustart" && !befehle.length) { sagt = "Erst kommt mindestens ein Pfeil. Den macht der runde Pfeil dann noch einmal."; return; }
        sagt = "";
        befehle = [...befehle, b];
    }
    function weg(i) { if (!laeuft && !fertig) { befehle = befehle.filter((b, j) => j !== i); if (!befehle.some(b => b !== "neustart")) befehle = []; kaputt = -1; sagt = ""; ort = start; } }
    function los() { if (laeuft || fertig || !befehle.length) return; ort = start; kaputt = -1; sagt = ""; stelle = -1; runden = 0; takt.start(); }
    function schritt() {
        stelle++;
        if (stelle >= befehle.length) { takt.stop(); stelle = -1; fehler++; sagt = "Funki ist noch nicht beim Fisch. Da fehlt noch etwas."; return; }
        const b = befehle[stelle];
        if (b === "neustart") {
            if (++runden > 12) { takt.stop(); stelle = -1; fehler++; sagt = "Funki läuft im Kreis. Ändere die Befehle vor dem runden Pfeil."; return; }
            stelle = -1;
            return;
        }
        const x = ort.x + wohin[b][0], y = ort.y + wohin[b][1];
        if (x < 0 || y < 0 || x >= spalten || y >= zeilen || karte[y][x] === "#") { takt.stop(); kaputt = stelle; stelle = -1; fehler++; sagt = "Hier geht es nicht weiter. Schau dir den roten Befehl an."; return; }
        ort = Qt.point(x, y);
        if (ort === ziel) { takt.stop(); stelle = -1; fertig = true; }
    }
    Timer { id: takt; interval: 430; repeat: true; onTriggered: feld.schritt() }
    Component.onCompleted: tasten.forceActiveFocus()
    Item {
        id: tasten
        Accessible.role: Accessible.Grouping
        Accessible.name: "Mit den Pfeiltasten Befehle geben, mit der Eingabetaste starten, mit der Rücktaste löschen"
        Keys.onPressed: e => {
            const b = ({ [Qt.Key_Up]: "hoch", [Qt.Key_Down]: "runter", [Qt.Key_Left]: "zurueck", [Qt.Key_Right]: "vor" })[e.key];
            if (b) feld.dazu(b);
            else if (e.key === Qt.Key_Backspace) feld.weg(feld.befehle.length - 1);
            else if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && !feld.fertig) feld.los();
            else if (feld.mit.schleife && e.text === "w") feld.dazu("neustart");
            else return;
            e.accepted = true;
        }
    }

    // ---- Garten
    Item {
        id: garten
        width: feld.mass * feld.spalten; height: feld.mass * feld.zeilen
        anchors.verticalCenter: parent.verticalCenter
        x: Math.max(0, (feld.width * .52 - width) / 2)
        Rectangle { anchors.fill: parent; anchors.margins: -6; radius: 12; color: "#b7dba0" }
        Repeater {
            model: feld.spalten * feld.zeilen
            Item {
                id: zelle
                required property int index
                readonly property string was: feld.karte[Math.floor(index / feld.spalten)][index % feld.spalten]
                x: (index % feld.spalten) * feld.mass; y: Math.floor(index / feld.spalten) * feld.mass
                width: feld.mass; height: feld.mass
                Rectangle { visible: zelle.was !== "#"; anchors.fill: parent; anchors.margins: 2; radius: 8; color: "#f4ead2" }
                Repeater {
                    model: zelle.was === "#" ? 4 : 0
                    Rectangle { required property int index; width: feld.mass * .56; height: width; radius: width / 2; x: feld.mass * (index % 2 ? .4 : .04); y: feld.mass * (index > 1 ? .4 : .04); color: index % 3 ? "#3f8f4a" : "#4da659" }
                }
                Image { visible: zelle.was === "F"; opacity: feld.fertig ? 0 : 1; anchors.centerIn: parent; width: feld.mass * .72; height: width * 2 / 3; source: Qt.resolvedUrl("../../daten/fisch.svg"); sourceSize: Qt.size(180, 120); smooth: true }
            }
        }
        Image {
            width: feld.mass * .8; height: feld.mass * .88
            x: feld.ort.x * feld.mass + (feld.mass - width) / 2
            y: feld.ort.y * feld.mass + (feld.mass - height) / 2
            source: Qt.resolvedUrl("../../daten/funki.svg")
            sourceSize: Qt.size(170, 190)
            smooth: true
            scale: feld.fertig ? 1.12 : 1
            Behavior on x { NumberAnimation { duration: Math.min(300, Thema.dauer * 2); easing.type: Easing.InOutQuad } }
            Behavior on y { NumberAnimation { duration: Math.min(300, Thema.dauer * 2); easing.type: Easing.InOutQuad } }
            Behavior on scale { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            Accessible.role: Accessible.Graphic
            Accessible.name: "Funki steht in Reihe " + (feld.ort.y + 1) + ", Spalte " + (feld.ort.x + 1)
        }
    }

    // ---- Befehle
    Column {
        x: feld.width * .56
        width: feld.width - x
        anchors.verticalCenter: parent.verticalCenter
        spacing: 12
        Satz { px: 17; font.weight: Font.Bold; text: "Deine Befehle" }
        Flow {
            width: parent.width
            spacing: 6
            Repeater {
                model: feld.hoechstens
                Rectangle {
                    id: platz
                    required property int index
                    readonly property string b: feld.befehle[index] || ""
                    readonly property bool jetzt: feld.stelle === index
                    width: 46; height: 46; radius: 8
                    color: feld.kaputt === index ? "#d8452b" : jetzt ? "#f2b134" : b ? Thema.akzent : "transparent"
                    border.width: b ? 0 : 2; border.color: Qt.alpha(Thema.text, .22)
                    Accessible.ignored: b === ""
                    Accessible.role: Accessible.Button
                    Accessible.name: "Befehl " + (index + 1) + ": " + (feld.worte[b] || "leer") + ". Anklicken löscht ihn."
                    Accessible.onPressAction: feld.weg(index)
                    Bild { visible: platz.b !== ""; anchors.centerIn: parent; width: 28; height: 28; zeichen: platz.b || "vor"; farbe: feld.kaputt === platz.index ? "#ffffff" : platz.jetzt ? "#221700" : Thema.akzenttext; strich: 2.4 }
                    MouseArea { anchors.fill: parent; enabled: platz.b !== ""; cursorShape: Qt.PointingHandCursor; onClicked: feld.weg(platz.index) }
                }
            }
        }
        Item {
            width: 3 * 66; height: 2 * 66
            Repeater {
                model: [["hoch", 1, 0], ["zurueck", 0, 1], ["runter", 1, 1], ["vor", 2, 1]].concat(feld.mit.schleife ? [["neustart", 2, 0]] : [])
                Taster {
                    required property var modelData
                    x: modelData[1] * 66; y: modelData[2] * 66
                    width: 60; height: 60
                    padding: 0; leftPadding: 0; rightPadding: 0
                    bild: modelData[0]
                    enabled: !feld.laeuft && !feld.fertig
                    opacity: enabled ? 1 : .5
                    focusPolicy: Qt.TabFocus
                    Accessible.name: feld.worte[modelData[0]]
                    onClicked: feld.dazu(modelData[0])
                }
            }
        }
        Row {
            spacing: 10
            Taster { betont: true; bild: "spiel"; text: "Los"; focusPolicy: Qt.TabFocus; enabled: feld.befehle.length > 0 && !feld.laeuft && !feld.fertig; opacity: enabled ? 1 : .5; onClicked: feld.los() }
            Taster { bild: "muell"; px: 16; text: "Alles löschen"; focusPolicy: Qt.TabFocus; enabled: feld.befehle.length > 0 && !feld.laeuft && !feld.fertig; opacity: enabled ? 1 : .5; onClicked: { feld.befehle = []; feld.kaputt = -1; feld.sagt = ""; feld.ort = feld.start; } }
        }
    }
}
