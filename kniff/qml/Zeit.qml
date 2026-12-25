import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import "Worte.js" as Worte

// Die Fläche hinter der Uhr (Win+C): bis zu drei Spalten mit Widgets, die sich jeder selbst zusammenstellt.
FocusScope {
    id: feld
    readonly property int spaltenbreite: 344
    readonly property int abstand: 12
    readonly property int breite: wahl ? 3 * spaltenbreite + 2 * abstand + 32 : Math.max(sichtbar, 1) * (spaltenbreite + abstand) - abstand + 32
    readonly property int hoehe: 16 + kopf.height + 12 + (wahl ? galerie.hoehe : Math.max(reihe.height, leer.visible ? 170 : 0)) + 16
    property date jetzt: new Date()
    readonly property string heute: Worte.schluessel(jetzt)
    property bool aendern: false        // Widgets verschieben und wegnehmen
    property bool wahl: false           // Auswahl neuer Widgets
    property int ueber: -1              // Spalte unter dem gezogenen Widget
    readonly property var anzahl: Widgets.anzahl
    readonly property int benutzt: anzahl.filter(n => n > 0).length
    readonly property int sichtbar: aendern ? Math.min(3, benutzt + 1) : benutzt
    readonly property var termine: Widgets.termine
    // Tag -> Termine; mehrtägige stehen an jedem ihrer Tage
    readonly property var nachTag: {
        const aus = {};
        for (const t of termine) {
            const d = Worte.ausSchluessel(t.tag);
            for (let i = 0; i < 62; i++) {
                const s = Worte.schluessel(d);
                if (s > t.letzter) break;
                (aus[s] = aus[s] || []).push(t);
                d.setDate(d.getDate() + 1);
            }
        }
        return aus;
    }
    signal blaettere(int um)

    function zeigeSpalte(i) { return aendern ? i < 3 && (anzahl[i] > 0 || erste(i)) : anzahl[i] > 0; }
    // Beim Ändern ist zusätzlich genau eine leere Spalte zu sehen.
    function erste(i) { return anzahl.indexOf(0) === i; }

    // Wohin gehört ein gezogenes Widget, dessen Mitte hier liegt?
    function ort(kennung, x, y) {
        for (let i = 0; i < 3; i++) {
            const s = spalten.itemAt(i);
            const p = s.mapFromItem(null, x, y);
            if (s.visible && p.x >= -feld.abstand && p.x < s.width) {
                return { spalte: i, platz: s.karten().filter(k => k.kennung !== kennung && k.y + k.height / 2 < p.y).length };
            }
        }
        return null;
    }

    Keys.onLeftPressed: blaettere(-1)
    Keys.onRightPressed: blaettere(1)
    Component.onCompleted: Widgets.oeffnen()
    Component.onDestruction: Widgets.schliessen()
    Timer { interval: 1000 - new Date().getMilliseconds(); running: true; repeat: true; onTriggered: { feld.jetzt = new Date(); interval = 1000 - feld.jetzt.getMilliseconds(); } }

    RowLayout {
        id: kopf
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 16 }
        spacing: 6
        Ueberschrift {
            Layout.fillWidth: true
            elide: Text.ElideRight
            text: feld.wahl ? "Widget hinzufügen" : feld.jetzt.toLocaleDateString(Qt.locale("de_DE"), "dddd, d. MMMM")
        }
        Bildknopf { visible: !feld.aendern && !feld.wahl; bild: "neustart"; groesse: 18; text: "Neu laden"; onClicked: Widgets.neuLaden() }
        Bildknopf { visible: !feld.aendern && !feld.wahl; bild: "stift"; groesse: 18; text: "Widgets ändern"; onClicked: feld.aendern = true }
        Knopf { visible: feld.aendern && !feld.wahl; bild: "plus"; text: feld.sichtbar > 1 ? "Widget hinzufügen" : "Neu"; onClicked: feld.wahl = true }
        Knopf { visible: feld.aendern || feld.wahl; betont: true; text: feld.wahl ? "Zurück" : "Fertig"; onClicked: feld.wahl ? feld.wahl = false : feld.aendern = false }
    }

    Rollfeld {
        id: rolle
        visible: !feld.wahl
        anchors { left: parent.left; right: parent.right; top: kopf.bottom; bottom: parent.bottom; leftMargin: 16; rightMargin: 4; topMargin: 12; bottomMargin: 16 }
        contentWidth: width - 12
        contentHeight: reihe.height
        Row {
            id: reihe
            width: rolle.width - 12
            spacing: feld.abstand
            Repeater {
                id: spalten
                model: 3
                Item {
                    id: bahn
                    required property int index
                    visible: feld.zeigeSpalte(index)
                    width: (reihe.width - (feld.sichtbar - 1) * feld.abstand) / Math.max(feld.sichtbar, 1)
                    height: Math.max(saeule.height, feld.aendern ? 220 : 0)
                    z: saeule.gezogen ? 5 : 0
                    function karten() { return Array.from(saeule.children).filter(k => k.kennung !== undefined); }
                    Rectangle {
                        visible: feld.aendern
                        anchors.fill: parent
                        anchors.margins: 0
                        radius: Thema.radius
                        color: feld.ueber === bahn.index ? Qt.alpha(Thema.akzent, .14) : "transparent"
                        border.width: feld.ueber === bahn.index || feld.anzahl[bahn.index] === 0 ? 1 : 0
                        border.color: Qt.alpha(feld.ueber === bahn.index ? Thema.akzent : Thema.text, .4)
                        Schrift {
                            visible: feld.anzahl[bahn.index] === 0
                            anchors.centerIn: parent
                            width: parent.width - 40
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            color: Thema.neben
                            text: "Ziehe ein Widget hierher"
                        }
                    }
                    Column {
                        id: saeule
                        property bool gezogen: false
                        width: parent.width
                        spacing: feld.abstand
                        Repeater {
                            model: Widgets.spalte(bahn.index)
                            WidgetKarte {
                                width: saeule.width
                                zeit: feld
                                spalte: bahn.index
                                onGezogenChanged: saeule.gezogen = gezogen
                            }
                        }
                    }
                }
            }
        }
    }

    ColumnLayout {
        id: leer
        visible: !feld.wahl && !feld.aendern && feld.benutzt === 0
        anchors.centerIn: parent
        spacing: 14
        Schrift { Layout.alignment: Qt.AlignHCenter; text: "Hier ist noch nichts."; color: Thema.neben }
        Knopf { Layout.alignment: Qt.AlignHCenter; betont: true; bild: "plus"; text: "Widget hinzufügen"; onClicked: { feld.aendern = true; feld.wahl = true; } }
    }

    WidgetWahl {
        id: galerie
        visible: feld.wahl
        anchors { left: parent.left; right: parent.right; top: kopf.bottom; bottom: parent.bottom; margins: 16; topMargin: 12 }
        onGewaehlt: art => { Widgets.neu(art); feld.wahl = false; }
    }
}
