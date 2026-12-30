import QtQuick
import QtQuick.Window

// Tastatur auf dem Bildschirm. Sie bekommt nie den Fokus, damit die Tasten dort ankommen, wo man schreibt.
Window {
    id: w
    title: "Rastona-Bildschirmtastatur"
    flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
    color: f.grund
    readonly property var f: D.farben
    readonly property var halt: D.halt
    readonly property var reihen: JSON.parse(D.tasten)
    Rectangle { width: parent.width; height: 2; y: D.liegtOben ? parent.height - 2 : 0; color: w.f.akzent }
    Column {
        id: feld
        x: 6; y: 8
        width: parent.width - 12
        height: parent.height - 16
        Repeater {
            model: w.reihen
            Row {
                id: reihe
                required property var modelData
                readonly property real einheit: feld.width / modelData.reduce((a, t) => a + t.breite, 0)
                height: feld.height / w.reihen.length
                Repeater {
                    model: reihe.modelData
                    Item {
                        id: taste
                        required property var modelData
                        readonly property var t: modelData
                        readonly property int stufe: t.halter ? w.halt[t.halter] : 0
                        width: reihe.einheit * t.breite
                        height: reihe.height
                        Accessible.role: Accessible.Button
                        Accessible.name: t.sagt
                        Accessible.onPressAction: { D.druecke(t.code); D.lasse(); }
                        Rectangle {
                            anchors { fill: parent; margins: 2 }
                            radius: Math.min(w.f.ecke, 8)
                            color: maus.pressed || taste.stufe === 2 ? w.f.akzent : taste.stufe === 1 ? Qt.tint(w.f.feld, Qt.alpha(w.f.akzent, .45)) : maus.containsMouse ? Qt.tint(w.f.feld, Qt.alpha(w.f.text, .18)) : w.f.feld
                            border { width: taste.stufe > 0 ? 2 : 1; color: taste.stufe > 0 ? w.f.akzent : Qt.alpha(w.f.text, .25) }
                            readonly property color schrift: maus.pressed || taste.stufe === 2 ? w.f.akzenttext : w.f.text
                            Text {
                                anchors.centerIn: parent
                                width: parent.width - 6
                                horizontalAlignment: Text.AlignHCenter
                                text: taste.t.name || (w.halt.altgr ? taste.t.dritte : w.halt.umschalt ? taste.t.gross : taste.t.klein) || " "
                                textFormat: Text.PlainText
                                color: parent.schrift
                                fontSizeMode: Text.HorizontalFit
                                minimumPixelSize: 9
                                font { family: w.f.schrift; pixelSize: Math.round(taste.height * (taste.t.name.length > 1 ? .3 : .42)) }
                            }
                            Text {
                                visible: !taste.t.name && !w.halt.altgr && taste.t.dritte !== ""
                                anchors { right: parent.right; bottom: parent.bottom; rightMargin: 6; bottomMargin: 2 }
                                text: taste.t.dritte
                                textFormat: Text.PlainText
                                color: Qt.alpha(parent.schrift, .75)
                                font { family: w.f.schrift; pixelSize: Math.round(taste.height * .22) }
                            }
                        }
                        MouseArea {
                            id: maus
                            anchors.fill: parent
                            hoverEnabled: true
                            onPressed: D.druecke(taste.t.code)
                            onReleased: D.lasse()
                            onCanceled: D.lasse()
                        }
                    }
                }
            }
        }
    }
}
