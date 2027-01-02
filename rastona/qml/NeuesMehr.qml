import QtQuick
import QtQuick.Layouts

// Eine Neuerung genauer: was daran neu ist, und Knöpfe, die genau dorthin führen.
// {t:aktion} in den Sätzen steht für die Tasten, die gerade gelten. Hat jemand sie abgeschaltet, entfällt der Satz.
FocusScope {
    id: mehr
    required property var alle
    required property int stelle
    readonly property var n: alle[stelle]
    readonly property var saetze: n.lang.map(satz).filter(s => s)
    readonly property var da: JSON.parse(Widgets.bestand).da.map(w => w.art)
    readonly property var arten: (n.widgets || []).map(a => Widgets.arten.find(w => w.art === a)).filter(w => w)
    readonly property string art: Array.isArray(n.tun) ? "" : (n.tun || "").split(":")[0]
    readonly property var worte: ({ einstellungen: "Einstellung zeigen", kurs: "In „Erste Schritte“ zeigen", skin: "Skin zeigen", widgets: "Verwaltung zeigen" })
    function satz(t) {
        let fehlt = false;
        const s = t.replace(/\{t:([\w-]+)\}/g, (_, w) => { if (!Werk.tasten[w]) fehlt = true; return (Werk.tasten[w] || []).join(" + "); });
        return fehlt ? "" : s;
    }
    function blaettere(um) { if (alle[stelle + um]) Neues.gewaehlt = alle[stelle + um].name; }
    onStelleChanged: { rolle.contentItem.contentY = 0; Qt.callLater(waehle); }      // erst wenn die Knöpfe der neuen Seite stehen
    Component.onCompleted: Qt.callLater(waehle)
    function waehle() { const k = kacheln.count ? kacheln.itemAt(0) : null; (los.visible ? los : k ? k.knopf : zurueck).forceActiveFocus(); }
    Keys.onLeftPressed: blaettere(-1)
    Keys.onRightPressed: blaettere(1)

    RowLayout {
        id: kopf
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 20 }
        spacing: 8
        Knopf { id: zurueck; bild: "zurueck"; text: "Alle Neuerungen"; onClicked: Neues.gewaehlt = "" }
        Item { Layout.fillWidth: true }
        Schrift { text: "Fassung " + mehr.n.fassung; font.pixelSize: 13; color: Thema.neben }
    }
    Rollfeld {
        id: rolle
        Keys.onLeftPressed: mehr.blaettere(-1)       // Das Rollfeld behielte beide Tasten sonst für sich.
        Keys.onRightPressed: mehr.blaettere(1)
        anchors { left: parent.left; right: parent.right; top: kopf.bottom; bottom: fuss.top; leftMargin: 20; rightMargin: 6; topMargin: 16; bottomMargin: 12 }
        contentWidth: width - 16
        contentHeight: spalte.height
        Column {
            id: spalte
            width: rolle.width - 16
            spacing: 12
            Row {
                width: parent.width
                spacing: 12
                Rectangle {
                    width: 52; height: 52; radius: 26
                    color: Qt.alpha(Thema.akzent, .2)
                    Bild { anchors.centerIn: parent; width: 28; height: 28; zeichen: mehr.n.bild; farbe: Thema.akzent }
                }
                Column {
                    width: parent.width - 66
                    spacing: 4
                    Ueberschrift { width: parent.width; text: mehr.n.name; wrapMode: Text.WordWrap }
                    Schrift { width: parent.width; text: mehr.n.kurz; color: Thema.neben; wrapMode: Text.WordWrap }
                }
            }
            Schrift { text: "Das ist neu"; font.weight: Font.DemiBold; color: Thema.akzent }
            Repeater {
                model: mehr.saetze
                Row {
                    id: zeile
                    required property string modelData
                    width: spalte.width
                    spacing: 10
                    Bild { y: 2; width: 16; height: 16; zeichen: "haken"; farbe: Thema.akzent }
                    Schrift { width: parent.width - 26; text: zeile.modelData; font.pixelSize: 16; wrapMode: Text.WordWrap }
                }
            }
            Column {
                visible: mehr.arten.length > 0
                width: parent.width
                spacing: 8
                Repeater {
                    id: kacheln
                    model: mehr.arten
                    Rectangle {
                        id: kachel
                        required property var modelData
                        readonly property alias knopf: knopf
                        readonly property bool vorhanden: mehr.da.includes(modelData.art)
                        width: spalte.width
                        height: Math.max(name.height + 20, 52)
                        radius: Thema.ecke
                        color: Qt.alpha(Thema.text, .06)
                        Bild { x: 14; anchors.verticalCenter: parent.verticalCenter; width: 24; height: 24; zeichen: kachel.modelData.bild; farbe: Thema.akzent }
                        Column {
                            id: name
                            anchors.verticalCenter: parent.verticalCenter
                            x: 52
                            width: knopf.x - x - 12
                            Schrift { width: parent.width; text: kachel.modelData.name; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                            Schrift { width: parent.width; text: kachel.modelData.hilfe; font.pixelSize: 13; color: Thema.neben; wrapMode: Text.WordWrap }
                        }
                        Knopf {
                            id: knopf
                            anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                            bild: kachel.vorhanden ? "ziel" : "plus"
                            text: kachel.vorhanden ? "Widget zeigen" : "Hinzufügen"
                            betont: mehr.arten.length === 1
                            Accessible.description: kachel.modelData.name
                            onActiveFocusChanged: if (activeFocus) {
                                const y = kachel.mapToItem(spalte, 0, 0).y, f = rolle.contentItem;
                                if (y < f.contentY) f.contentY = y; else if (y + kachel.height > f.contentY + rolle.height) f.contentY = y + kachel.height - rolle.height;
                            }
                            onClicked: Neues.zeigeWidget(kachel.modelData.art)
                        }
                    }
                }
            }
            Flow {
                width: parent.width
                spacing: 8
                topPadding: 4
                Knopf { id: los; visible: !!mehr.n.tun; betont: true; bild: "ziel"; text: mehr.worte[mehr.art] || "Ausprobieren"; onClicked: Neues.probiere(mehr.n.name) }
                Knopf { visible: !!mehr.n.anleitung; bild: "liste"; text: "Schritt für Schritt"; onClicked: Neues.anleitung(mehr.n.anleitung) }
            }
        }
    }
    RowLayout {
        id: fuss
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 20; rightMargin: 20; bottomMargin: 16 }
        Knopf { enabled: mehr.stelle > 0; bild: "zurueck"; text: "Vorherige"; onClicked: mehr.blaettere(-1) }
        Item { Layout.fillWidth: true }
        Schrift { text: "Seite " + (mehr.stelle + 1) + " von " + mehr.alle.length; font.pixelSize: 13; color: Thema.neben }
        Item { Layout.fillWidth: true }
        Knopf { enabled: mehr.stelle < mehr.alle.length - 1; bild: "vor"; text: "Nächste"; onClicked: mehr.blaettere(1) }
    }
}
