import QtQuick
import QtQuick.Controls.Basic

// „Erweitert“: alles, was man einstellen kann, aber nicht muss
Tafel {
    id: p
    property var befehle
    property int seite: 0
    property string faengt: ""      // Befehl, der gerade auf eine neue Taste wartet
    property string fehler: ""
    readonly property var seiten: befehle.optionen.map(x => x.seite).concat(D.werte.bastler ? ["Eigene Aktionen", "Tasten"] : [])
    readonly property var zeichen: [["Ansicht", "auge"], ["Bedienung", "maus"], ["Werkzeuge", "zahnrad"], ["Eigene Aktionen", "blitz"], ["Tasten", "tastatur"]].reduce((o, x) => { o[x[0]] = x[1]; return o; }, {})
    titel: "Erweitert"
    width: Math.min(780, parent ? parent.width - 40 : 780); height: Math.min(560, parent ? parent.height - 40 : 560)
    closePolicy: faengt ? Popup.NoAutoClose : Popup.CloseOnEscape | Popup.CloseOnPressOutside
    onOpened: { faengt = ""; fehler = ""; }
    Column {
        id: links
        y: 44; width: 170; spacing: 4
        Repeater {
            model: p.seiten
            Rectangle {
                required property string modelData
                required property int index
                width: 170; height: 38; radius: F.klein
                color: p.seite === index ? F.wahl : sm.containsMouse ? F.kartenhauch : "transparent"
                Z { x: 11; anchors.verticalCenter: parent.verticalCenter; zeichen: p.zeichen[modelData]; farbe: p.seite === index ? F.akzentwort : F.neben }
                T { x: 40; anchors.verticalCenter: parent.verticalCenter; text: modelData; font.weight: p.seite === index ? Font.DemiBold : Font.Normal }
                MouseArea { id: sm; anchors.fill: parent; hoverEnabled: true; onClicked: p.seite = index }
            }
        }
    }
    Flickable {
        id: rechts
        anchors { left: links.right; leftMargin: 24; top: parent.top; topMargin: 44; right: parent.right; bottom: parent.bottom }
        contentHeight: lader.height; clip: true; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Rollbalken {}
        Loader { id: lader; width: rechts.width - 14; sourceComponent: p.seite < p.befehle.optionen.length ? werte : p.seiten[p.seite] === "Tasten" ? tasten : aktionen }
    }
    Component {
        id: werte
        Column {
            Repeater {
                model: p.befehle.optionen[Math.min(p.seite, 2)].liste.filter(o => !o.nerd || D.werte.bastler)
                Item {
                    id: o
                    required property var modelData
                    required property int index
                    readonly property var wert: D.werte[modelData.k]
                    readonly property bool unten: ["mehrere", "ort", "programm"].includes(modelData.art)
                    width: parent.width; height: (unten ? tx.height + 14 + mehr.height : tx.height) + 24
                    Column {
                        id: tx
                        y: 11; width: parent.width - (o.unten ? 0 : 210); spacing: 4
                        T { width: parent.width; text: o.modelData.name; wrapMode: Text.Wrap }
                        T { visible: !!o.modelData.hilfe; width: parent.width; text: o.modelData.hilfe || ""; color: F.neben; font.pixelSize: 13; wrapMode: Text.Wrap }
                    }
                    Schalter { visible: o.modelData.art === "schalter"; anchors { right: parent.right; verticalCenter: parent.verticalCenter } an: o.wert === true; onGeklickt: D.setze(o.modelData.k, !an); Accessible.name: o.modelData.name }
                    Row {
                        visible: o.modelData.art === "wahl"; anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 4
                        Repeater { model: o.modelData.art === "wahl" ? o.modelData.werte : []; Marke { required property var modelData; text: modelData[1]; an: o.wert === modelData[0]; onGeklickt: D.setze(o.modelData.k, modelData[0]) } }
                    }
                    Regler { visible: o.modelData.art === "regler"; anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: 190; from: o.modelData.von || 0; to: o.modelData.bis || 1; value: visible ? o.wert : 0; onMoved: D.setze(o.modelData.k, value) }
                    Flow {
                        id: mehr
                        visible: o.unten; y: tx.y + tx.height + 9; width: parent.width; spacing: 6
                        Repeater {
                            model: o.modelData.art === "mehrere" ? o.modelData.werte : []
                            Marke {
                                required property var modelData
                                text: modelData[1]; an: o.wert.includes(modelData[0])
                                onGeklickt: { const reihe = o.modelData.werte.map(x => x[0]); D.setze(o.modelData.k, reihe.filter(x => x === modelData[0] ? !an : o.wert.includes(x))); }
                            }
                        }
                        Repeater {
                            model: o.modelData.art === "programm" ? o.modelData.werte : []
                            Marke { required property var modelData; text: modelData[1]; an: o.wert === modelData[0]; onGeklickt: D.setze(o.modelData.k, modelData[0]) }
                        }
                        Repeater {
                            model: o.modelData.art === "ort" ? [["rastona:start", "Startseite"], ["", "Persönlicher Ordner"], [p.befehle.i.blick ? p.befehle.i.blick.uri : "", "Hier: " + (p.befehle.i.blick ? p.befehle.i.blick.titel : "")]].filter((x, n) => n < 2 || x[0].startsWith("file:")) : []
                            Marke { required property var modelData; text: modelData[1]; an: o.wert === modelData[0]; onGeklickt: D.setze("startort", modelData[0]) }
                        }
                    }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: F.linie; opacity: .6 }
                }
            }
        }
    }
    Component {
        id: aktionen
        Column {
            spacing: 12
            T { width: parent.width; wrapMode: Text.Wrap; color: F.neben; text: "Eigene Befehle für das Rechtsklickmenü. %f ist die erste gewählte Datei, %F sind alle, %n ist der Name, %d der Ordner. Beispiel: convert %f -resize 50% klein-%n" }
            Repeater {
                model: D.werte.aktionen
                Rectangle {
                    id: ak
                    required property var modelData
                    required property int index
                    width: parent.width; height: 54; radius: F.klein; color: Qt.alpha(F.text, .05)
                    T { x: 13; y: 8; width: parent.width - 60; text: ak.modelData.name; font.weight: Font.DemiBold }
                    T { x: 13; y: 29; width: parent.width - 60; text: ak.modelData.befehl; font.family: "monospace"; font.pixelSize: 12; color: F.neben }
                    Taster { anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } zeichen: "muell"; hilfe: "Aktion entfernen"; onClicked: D.setze("aktionen", D.werte.aktionen.filter((_, n) => n !== ak.index)) }
                }
            }
            Rectangle {
                width: parent.width; height: neu.height + 26; radius: F.klein; color: "transparent"; border.color: F.linie
                Column {
                    id: neu
                    property string fuer: "alles"
                    x: 13; y: 13; width: parent.width - 26; spacing: 8
                    Feld { id: an; width: parent.width; placeholderText: "Name, zum Beispiel „Bild verkleinern“" }
                    Feld { id: ab; width: parent.width; placeholderText: "Befehl"; font.family: "monospace" }
                    Row { spacing: 6; Repeater { model: [["alles", "Immer"], ["dateien", "Dateien"], ["ordner", "Ordner"], ["bilder", "Bilder"]]; Marke { required property var modelData; text: modelData[1]; an: neu.fuer === modelData[0]; onGeklickt: neu.fuer = modelData[0] } } }
                    Knopf { text: "Aktion hinzufügen"; betont: true; enabled: an.text.trim() !== "" && ab.text.trim() !== ""; onClicked: { D.setze("aktionen", D.werte.aktionen.filter(x => x.name !== an.text.trim()).concat([{ name: an.text.trim(), befehl: ab.text.trim(), fuer: neu.fuer }])); an.text = ""; ab.text = ""; } }
                }
            }
        }
    }
    Component {
        id: tasten
        Column {
            id: ts
            focus: true
            T { width: parent.width; bottomPadding: 8; wrapMode: Text.Wrap; color: p.fehler ? (F.dunkel ? "#ff8a8a" : "#c42b1c") : F.neben; text: p.fehler || (p.faengt ? "Drück jetzt die neue Taste. Esc bricht ab, die Rücktaste entfernt die Taste." : "Klick auf eine Taste, um sie zu ändern.") }
            Keys.onPressed: e => {
                if (!p.faengt) return;
                e.accepted = true;
                if ([Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_AltGr].includes(e.key)) return;
                const id = p.faengt, neu = Object.assign({}, D.werte.tasten);
                if (e.key === Qt.Key_Escape) { p.faengt = ""; return; }
                const t = e.key === Qt.Key_Backspace && !e.modifiers ? "" : D.tastenname(e.key, e.modifiers);
                if (t) {
                    if (!(e.modifiers & (Qt.ControlModifier | Qt.AltModifier)) && !/F\d+$/.test(t)) { p.fehler = "Nimm bitte Strg, Alt oder eine F-Taste dazu."; return; }
                    const wer = p.befehle.alle.find(x => x.id !== id && p.befehle.tastenVon(x).includes(t));
                    if (wer) { p.fehler = p.befehle.deutsch(t) + " gehört schon zu „" + wer.name + "“."; return; }
                    if (["Ctrl+A", "Ctrl+C", "Ctrl+X", "Ctrl+V", "Ctrl+Z"].includes(t) || /^Alt\+[1-9]$/.test(t)) { p.fehler = p.befehle.deutsch(t) + " ist fest vergeben."; return; }
                }
                neu[id] = t;
                D.setze("tasten", neu); p.faengt = ""; p.fehler = "";
            }
            Repeater {
                model: p.befehle.alle
                Rectangle {
                    id: tz
                    required property var modelData
                    readonly property bool eigen: D.werte.tasten[modelData.id] !== undefined
                    width: ts.width; height: 36; radius: F.klein; color: p.faengt === modelData.id ? F.wahl : tm.containsMouse ? F.kartenhauch : "transparent"
                    Z { x: 9; anchors.verticalCenter: parent.verticalCenter; zeichen: tz.modelData.zeichen; farbe: F.neben }
                    T { x: 38; width: parent.width - 220; anchors.verticalCenter: parent.verticalCenter; text: tz.modelData.name }
                    T { anchors { right: parent.right; rightMargin: 42; verticalCenter: parent.verticalCenter } text: p.faengt === tz.modelData.id ? "…" : p.befehle.taste(tz.modelData.id) || "keine"; font.weight: tz.eigen ? Font.DemiBold : Font.Normal; color: tz.eigen ? F.akzentwort : F.neben }
                    MouseArea { id: tm; anchors.fill: parent; hoverEnabled: true; onClicked: { p.fehler = ""; p.faengt = tz.modelData.id; ts.forceActiveFocus(); } }
                    Taster { visible: tz.eigen; anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } hoehe: 28; zeichen: "widerruf"; hilfe: "Wie am Anfang"; onClicked: { const n = Object.assign({}, D.werte.tasten); delete n[tz.modelData.id]; D.setze("tasten", n); } }
                }
            }
        }
    }
}
