import QtQuick
import QtQuick.Window

// Eine Taste genügt: unten ein Streifen mit Kacheln, auf dem Bildschirm ein Rahmen, der weiterwandert.
Window {
    id: w
    title: "Rastona-Eine-Taste"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus
    color: f.grund
    height: 230
    readonly property var f: D.farben
    readonly property var s: JSON.parse(D.stand)
    readonly property var zeilen: {
        const aus = [];
        s.kacheln.forEach((k, i) => { (aus[k.zeile] = aus[k.zeile] || []).push(Object.assign({ nr: i }, k)); });
        return aus.filter(z => z);
    }
    // Hält den Platz frei, den der Streifen bedeckt
    property Window halter: Window {
        title: "Rastona-Eine-Taste-Platz"
        flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
        color: w.f.grund
        height: 1
    }
    // Vier schmale Fenster statt eines durchsichtigen: So geht es auch ohne Durchsichtigkeit, und dazwischen bleibt alles anklickbar.
    property Instantiator rahmen: Instantiator {
        model: 4
        delegate: Window {
            required property int index
            readonly property var r: w.s.rahmen || { x: 0, y: 0, b: 0, h: 0 }
            readonly property int dick: 7
            readonly property bool stehend: index > 1
            title: "Rastona-Eine-Taste-Rahmen"
            flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
            color: "black"
            visible: w.s.rahmen !== null && !w.s.ruht
            x: index === 3 ? r.x + r.b : r.x - dick
            y: index === 1 ? r.y + r.h : index === 0 ? r.y - dick : r.y
            width: stehend ? dick : r.b + 2 * dick
            height: stehend ? Math.max(1, r.h) : dick
            onVisibleChanged: if (visible) raise()
            Rectangle {
                anchors { fill: parent; leftMargin: parent.stehend ? 1 : 1; rightMargin: 1; topMargin: parent.stehend ? 0 : 1; bottomMargin: parent.stehend ? 0 : 1 }
                color: "white"
                Rectangle { anchors { fill: parent; leftMargin: 1; rightMargin: 1; topMargin: parent.parent.stehend ? 0 : 1; bottomMargin: parent.parent.stehend ? 0 : 1 } color: w.f.akzent }
            }
        }
    }
    Rectangle { width: parent.width; height: 2; color: w.f.akzent }
    Text {
        id: titel
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
        textFormat: Text.PlainText
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
        text: w.s.ruht && w.s.kacheln.length ? "Pause. Drück deine Taste, dann geht es weiter." : w.s.rahmen && w.s.name ? w.s.name : w.s.titel
        color: w.f.text
        font { family: w.f.schrift; pixelSize: 21; bold: true }
    }
    Column {
        anchors { left: parent.left; right: parent.right; top: titel.bottom; bottom: fuss.top; leftMargin: 10; rightMargin: 10; topMargin: 8; bottomMargin: 4 }
        opacity: w.s.ruht ? .45 : 1
        Repeater {
            model: w.zeilen
            Row {
                id: zeile
                required property var modelData
                readonly property real feld: Math.min(parent.width / modelData.length, w.zeilen.length > 3 ? parent.width / 8 : 260)
                height: parent.height / w.zeilen.length
                anchors.horizontalCenter: parent.horizontalCenter
                Repeater {
                    model: zeile.modelData
                    Item {
                        id: kachel
                        required property var modelData
                        readonly property bool an: w.s.an.includes(modelData.nr) && !w.s.ruht
                        readonly property bool flach: height < 64
                        width: zeile.feld; height: zeile.height
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.name
                        Rectangle {
                            anchors { fill: parent; margins: 2 }
                            radius: Math.min(w.f.ecke, 8)
                            color: kachel.an ? w.f.akzent : w.f.feld
                            border { width: kachel.an ? 3 : 1; color: kachel.an ? w.f.akzenttext : Qt.alpha(w.f.text, .25) }
                            Column {
                                anchors.centerIn: parent
                                width: parent.width - 10
                                spacing: 4
                                Text {
                                    visible: text !== "" && !kachel.flach
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    textFormat: Text.PlainText
                                    text: kachel.modelData.zeichen
                                    color: kachel.an ? w.f.akzenttext : w.f.text
                                    font { family: w.f.schrift; pixelSize: Math.min(40, kachel.height * .36) }
                                }
                                Text {
                                    width: parent.width
                                    horizontalAlignment: Text.AlignHCenter
                                    textFormat: Text.PlainText
                                    wrapMode: kachel.flach ? Text.NoWrap : Text.Wrap
                                    maximumLineCount: kachel.flach ? 1 : 2
                                    elide: Text.ElideRight
                                    text: kachel.modelData.name
                                    color: kachel.an ? w.f.akzenttext : w.f.text
                                    font { family: w.f.schrift; pixelSize: kachel.modelData.name.length === 1 ? Math.min(28, kachel.height * .62) : Math.min(18, Math.max(12, kachel.height * .45)); bold: kachel.an || kachel.modelData.name.length === 1 }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    Text {
        id: fuss
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 6 }
        horizontalAlignment: Text.AlignHCenter
        textFormat: Text.PlainText
        text: "Zum Beenden dreimal schnell Esc drücken"
        color: w.f.neben
        font { family: w.f.schrift; pixelSize: 13 }
    }
}
