import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

// Die Fläche hinter der Uhr (Win+C): mehrere Spalten mit Widgets, die sich jeder selbst zusammenstellt.
FocusScope {
    id: feld
    readonly property int spaltenbreite: Widgets.allgemein.breite
    readonly property int abstand: Widgets.allgemein.abstand
    // Eine Spalte mit einem geteilten Widget wird breiter, damit beide Hälften lesbar bleiben.
    function spaltenmass(i) { return Widgets.breit[i] ? Math.max(spaltenbreite, 500) : spaltenbreite; }
    readonly property int summe: [0, 1, 2, 3, 4].reduce((s, i) => s + (zeigeSpalte(i) ? spaltenmass(i) : 0), 0)
    readonly property int breite: wahl ? 1088 : bastler ? 420 : Math.max(summe, spaltenbreite) + (Math.max(sichtbar, 1) - 1) * abstand + 32
    readonly property int hoehe: 16 + kopf.height + 12 + (wahl ? galerie.hoehe : bastler ? allgemein.hoehe : Math.max(reihe.y + reihe.height, leer.visible ? 170 : 0)) + 16
    readonly property date jetzt: lauf.jetzt
    readonly property string heute: lauf.heute
    property bool aendern: false        // Widgets verschieben und wegnehmen
    readonly property bool ordnen: aendern && !wahl && !bastler
    property bool wahl: false           // Auswahl neuer Widgets
    property bool bastler: false        // Einstellungen für die ganze Fläche
    property int ueber: -1              // Spalte unter dem gezogenen Widget
    readonly property var anzahl: Widgets.anzahl
    readonly property int benutzt: anzahl.filter(n => n > 0).length
    readonly property int sichtbar: [0, 1, 2, 3, 4].filter(i => zeigeSpalte(i)).length
    readonly property var termine: lauf.termine
    readonly property var nachTag: lauf.nachTag
    signal blaettere(int um)

    function zeigeSpalte(i) { return anzahl[i] > 0 || aendern && i < Widgets.allgemein.spalten && erste(i); }
    // Beim Ändern ist zusätzlich genau eine leere Spalte zu sehen.
    function erste(i) { return anzahl.indexOf(0) === i; }

    // Wohin gehört ein gezogenes Widget, dessen Mitte hier liegt?
    function ort(kennung, x, y) {
        for (let i = 0; i < 5; i++) {
            const s = spalten.itemAt(i);
            const p = s.mapFromItem(null, x, y);
            if (s.visible && p.x >= -feld.abstand && p.x < s.width) {
                return { spalte: i, platz: s.karten().filter(k => k.kennung !== kennung && k.y + k.height / 2 < p.y).length };
            }
        }
        return null;
    }

    function drin(x, y) { return x > -20 && y > -20 && x < width + 20 && y < height + 20; }
    property bool fuerTisch: false      // Das nächste neue Widget kommt gleich auf den Schreibtisch.

    Keys.onLeftPressed: blaettere(-1)
    Keys.onRightPressed: blaettere(1)
    Component.onCompleted: { Widgets.oeffnen(); if (Widgets.nimmTischwunsch()) wahl = fuerTisch = true; }
    Component.onDestruction: Widgets.schliessen()
    Zeitlauf { id: lauf }

    RowLayout {
        id: kopf
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 16 }
        spacing: 6
        Ueberschrift {
            Layout.fillWidth: true
            elide: Text.ElideRight
            text: feld.wahl ? "Widget hinzufügen" : feld.bastler ? "Für Experten" : feld.aendern && !Widgets.rueckholbar ? "Zieh die Widgets, wohin du magst, auch auf den Schreibtisch" : feld.jetzt.toLocaleDateString(Qt.locale("de_DE"), "dddd, d. MMMM")
        }
        Bildknopf { visible: !feld.aendern && !feld.wahl; bild: "neustart"; groesse: 18; text: "Neu laden"; onClicked: Widgets.neuLaden() }
        Bildknopf { visible: !feld.aendern && !feld.wahl; bild: "stift"; groesse: 18; text: "Widgets ändern"; onClicked: feld.aendern = true }
        Knopf { visible: !feld.wahl && !feld.bastler && Widgets.rueckholbar !== ""; bild: "widerruf"; text: feld.sichtbar > 1 ? Widgets.rueckholbar + " zurückholen" : "Zurückholen"; onClicked: Widgets.zurueckholen() }
        Bildknopf { visible: feld.ordnen; bild: "zahnrad"; groesse: 18; text: "Für Experten"; onClicked: feld.bastler = true }
        Knopf { visible: feld.ordnen; bild: "plus"; text: feld.sichtbar > 1 ? "Widget hinzufügen" : "Neu"; onClicked: feld.wahl = true }
        Knopf { visible: feld.aendern || feld.wahl; betont: true; text: feld.wahl || feld.bastler ? "Zurück" : "Fertig"; onClicked: feld.wahl ? feld.wahl = false : feld.bastler ? feld.bastler = false : feld.aendern = false }
    }

    Rollfeld {
        id: rolle
        visible: !feld.wahl && !feld.bastler
        anchors { left: parent.left; right: parent.right; top: kopf.bottom; bottom: parent.bottom; leftMargin: 16; rightMargin: 4; topMargin: 12; bottomMargin: 16 }
        contentWidth: width - 12
        contentHeight: reihe.y + reihe.height
        WidgetTipp {
            id: nadeltipp
            width: rolle.width - 12
            kennung: "widget-schreibtisch"
            passt: !feld.aendern && feld.benutzt > 0 && !Widgets.draussen && (Widgets.kalender.length > 0 || K.gelernt.includes("widget-kalender"))
            text: "Jedes Widget kann auch auf dem Schreibtisch liegen. Dort lässt es sich verschieben und größer ziehen."
            knopf: "Zeig mir, wie"
            onGedrueckt: feld.aendern = true
        }
        Row {
            id: reihe
            y: nadeltipp.visible ? nadeltipp.height + 12 : 0
            width: rolle.width - 12
            spacing: feld.abstand
            Repeater {
                id: spalten
                model: 5
                Item {
                    id: bahn
                    required property int index
                    visible: feld.zeigeSpalte(index)
                    width: (reihe.width - (feld.sichtbar - 1) * feld.abstand) * feld.spaltenmass(index) / Math.max(feld.summe, 1)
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
        onGewaehlt: art => {
            const neu = Widgets.neu(art);
            feld.wahl = false;
            if (feld.fuerTisch) { Widgets.docke(neu, "tisch"); K.klappe_zu(); }
        }
    }

    ColumnLayout {
        id: allgemein
        readonly property var a: Widgets.allgemein
        readonly property int hoehe: implicitHeight
        visible: feld.bastler && !feld.wahl
        anchors { left: parent.left; right: parent.right; top: kopf.bottom; margins: 16; topMargin: 12 }
        spacing: 8
        component Regler: ColumnLayout {
            id: r
            property string name
            property string was
            property string einheit: ""
            property alias von: schieber.from
            property alias bis: schieber.to
            property alias schritt: schieber.stepSize
            spacing: 0
            RowLayout {
                Schrift { Layout.fillWidth: true; text: r.name }
                Schrift { text: allgemein.a[r.was] + " " + r.einheit; color: Thema.neben }
            }
            Schieber {
                id: schieber
                Layout.fillWidth: true
                Accessible.name: r.name
                onMoved: Widgets.allgemeinSetzen(r.was, Math.round(value))
                Binding on value { when: !schieber.pressed; value: allgemein.a[r.was]; restoreMode: Binding.RestoreNone }
            }
        }
        Regler { name: "Höchstens so viele Spalten"; was: "spalten"; von: 1; bis: 5; schritt: 1 }
        Regler { name: "Breite einer Spalte"; was: "breite"; von: 280; bis: 640; schritt: 4; einheit: "Punkte" }
        Regler { name: "Abstand"; was: "abstand"; von: 0; bis: 40; schritt: 2; einheit: "Punkte" }
        Regler { name: "An Termine erinnern"; was: "vorher"; von: 0; bis: 120; schritt: 5; einheit: "Min. vorher" }
        Umschalter { text: "Auf dem Schreibtisch festhalten: nichts verrutscht"; checked: allgemein.a.festgestellt; onToggled: Widgets.allgemeinSetzen("festgestellt", checked) }
        Umschalter { text: "Auch an Termine aus verbundenen Kalendern"; checked: allgemein.a.fremd; onToggled: Widgets.allgemeinSetzen("fremd", checked) }
        Flow {
            Layout.fillWidth: true
            Layout.topMargin: 6
            spacing: 6
            Knopf { text: "Aufbau speichern"; bild: "runterladen"; onClicked: Widgets.aufbauSichern() }
            Knopf { text: "Aufbau laden"; bild: "ordner"; onClicked: Widgets.aufbauLaden() }
        }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Die Datei enthält auch Notizen, Aufgaben und eigene Termine, aber keine Passwörter. Was jedes Widget sonst noch kann, steht hinter seinem Zahnrad." }
    }
}
