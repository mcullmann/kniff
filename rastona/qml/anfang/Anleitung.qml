import QtQuick
import QtQuick.Layouts
import ".."

// Eine Anleitung: wozu, Schritt für Schritt, die Tasten dazu und ein Knopf zum Ausprobieren.
// {t:aktion} in den Texten steht für die Tasten, die gerade gelten. Hat jemand sie abgeschaltet, entfällt der Satz.
Item {
    id: seite
    property var a: null
    property bool letzte: false
    signal weiter()
    function waehle() { vor.forceActiveFocus(); }
    readonly property var plan: Werk.tasten
    readonly property var schritte: a ? a.schritte.map(satz).filter(s => s) : []
    readonly property var zeilen: a && a.tasten ? a.tasten.filter(t => plan[t]) : []
    function satz(t) {
        let fehlt = false;
        const s = t.replace(/\{t:([\w-]+)\}/g, (_, w) => { if (!plan[w]) fehlt = true; return (plan[w] || []).join(" + "); });
        return fehlt ? "" : s;
    }
    Rollfeld {
        id: rolle
        anchors { top: parent.top; left: parent.left; right: parent.right; bottom: unten.top; bottomMargin: 12 }
        Column {
            width: rolle.width - 12
            spacing: 14
            RowLayout {
                width: parent.width
                spacing: 18
                Rectangle {
                    Layout.preferredWidth: 72; Layout.preferredHeight: 72; radius: 36
                    color: Qt.alpha(Thema.akzent, .2)
                    Bild { anchors.centerIn: parent; width: 38; height: 38; zeichen: seite.a ? seite.a.bild : ""; strich: 1.4 }
                }
                Column {
                    Layout.fillWidth: true
                    spacing: 4
                    Satz { width: parent.width; px: 26; font.weight: Font.Bold; text: seite.a ? seite.a.name : "" }
                    Satz { width: parent.width; px: 18; color: Thema.neben; text: seite.a ? seite.a.kurz : "" }
                }
            }
            Flaeche {
                width: parent.width
                height: reihe.height + 32
                Column {
                    id: reihe
                    x: 18; y: 16
                    width: parent.width - 36
                    spacing: 12
                    Repeater {
                        model: seite.schritte
                        Item {
                            id: schritt
                            required property string modelData
                            required property int index
                            width: reihe.width
                            height: Math.max(34, wort.implicitHeight)
                            Accessible.role: Accessible.StaticText
                            Accessible.name: (index + 1) + ". " + modelData
                            Rectangle {
                                width: 32; height: 32; radius: 16; color: Thema.akzent
                                Satz { anchors.centerIn: parent; px: 16; font.weight: Font.Bold; color: Thema.akzenttext; text: schritt.index + 1 }
                            }
                            Satz { id: wort; x: 46; width: parent.width - x; anchors.verticalCenter: parent.verticalCenter; px: 18; text: schritt.modelData }
                        }
                    }
                }
            }
            Flow {
                visible: seite.zeilen.length > 0
                width: parent.width
                spacing: 10
                Repeater {
                    model: seite.zeilen
                    Flaeche {
                        id: zeile
                        required property string modelData
                        width: inhalt.width + 28
                        height: inhalt.height + 18
                        Accessible.role: Accessible.StaticText
                        Accessible.name: seite.plan[modelData].join(" + ") + ": " + Werk.aktionsname(modelData)
                        Row {
                            id: inhalt
                            anchors.centerIn: parent
                            spacing: 6
                            Repeater { model: seite.plan[zeile.modelData] || []; Taste { required property string modelData; anchors.verticalCenter: parent.verticalCenter; text: modelData; schrift: Thema.text; groesse: 15 } }
                            Satz { anchors.verticalCenter: parent.verticalCenter; leftPadding: 6; px: 15; wrapMode: Text.NoWrap; text: Werk.aktionsname(zeile.modelData) }
                        }
                    }
                }
            }
            Row {
                visible: !!(seite.a && seite.a.tipp)
                width: parent.width
                spacing: 10
                Bild { width: 24; height: 24; zeichen: "tipp"; farbe: Thema.akzent }
                Satz { width: parent.width - 34; px: 17; text: seite.a && seite.a.tipp ? seite.a.tipp : "" }
            }
        }
    }
    RowLayout {
        id: unten
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        spacing: 12
        Taster { visible: !!(seite.a && seite.a.tun); bild: "spiel"; betont: true; text: seite.a && seite.a.knopf ? seite.a.knopf : ""; onClicked: Anfang.probiere(seite.a.id) }
        Item { Layout.fillWidth: true }
        Taster { id: vor; bild: seite.letzte ? "haken" : "vor"; text: seite.letzte ? "Fertig" : "Nächste Anleitung"; onClicked: seite.weiter() }
    }
}
