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
    readonly property int breite: wahl ? 1088 : bastler ? 420 : liste ? 640 : Math.max(summe, spaltenbreite) + (Math.max(sichtbar, 1) - 1) * abstand + 32
    readonly property int hoehe: 16 + kopf.height + 12 + (wahl ? galerie.hoehe : bastler ? allgemein.hoehe : liste ? verwalten.hoehe : Math.max(reihe.y + reihe.height, leer.visible ? 170 : 0)) + 16
    readonly property date jetzt: lauf.jetzt
    readonly property string heute: lauf.heute
    property bool aendern: false        // Widgets verschieben und wegnehmen
    property bool liste: false          // Widgets verwalten
    readonly property bool ordnen: aendern && !unterseite
    readonly property bool unterseite: wahl || bastler || liste
    readonly property var saetze: JSON.parse(Widgets.bestand)
    onUnterseiteChanged: if (!unterseite) fuerTisch = false
    // Was neu erscheint, blendet ein; die Fläche wächst dabei weich mit (Klappfenster.weich).
    component Auftritt: NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Thema.dauer; easing.type: Easing.InOutQuad }
    Auftritt { id: wechsel; target: reihe; from: .1 }
    property string satz: saetze.satz
    onSatzChanged: wechsel.restart()
    function karte(kennung) {
        for (let i = 0; i < 5; i++) for (const k of spalten.itemAt(i).karten()) if (k.kennung === kennung) return k;
        return null;
    }
    function zeige(kennung, einstellen) { ziel.kennung = kennung; ziel.einstellen = einstellen; ziel.restart(); }
    Connections { target: Widgets; function onGezeigtesNeu(kennung) { feld.zeige(kennung, false); } }
    Timer {
        id: ziel
        property string kennung
        property bool einstellen: false
        interval: 60
        onTriggered: {
            const k = feld.karte(kennung);
            if (!k || feld.unterseite) return;
            if (einstellen) k.einstellen = true;
            const f = rolle.contentItem, y = k.mapToItem(reihe, 0, 0).y + reihe.y;
            if (y < f.contentY || y + k.height > f.contentY + f.height) { fahrt.to = Math.max(0, Math.min(y - 12, f.contentHeight - f.height)); fahrt.restart(); }
            k.leuchte();
        }
    }
    NumberAnimation { id: fahrt; target: rolle.contentItem; property: "contentY"; duration: Thema.dauer; easing.type: Easing.OutCubic }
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
            text: feld.wahl ? "Widget hinzufügen" : feld.bastler ? "Für Experten" : feld.liste ? "Widgets verwalten" : feld.aendern && !Widgets.rueckholbar ? "Zieh die Widgets, wohin du magst" : feld.jetzt.toLocaleDateString(Qt.locale("de_DE"), "dddd, d. MMMM")
        }
        Bildknopf { visible: Widgets.amRand && !feld.aendern && !feld.unterseite; bild: "randleiste"; groesse: 18; text: Widgets.randZu ? "Widgets am Rand zeigen" : "Widgets am Rand verstecken"; onClicked: Widgets.randUm() }
        Bildknopf { visible: !feld.aendern && !feld.unterseite; bild: "neustart"; groesse: 18; text: "Neu laden"; onClicked: Widgets.neuLaden() }
        Bildknopf { visible: !feld.aendern && !feld.unterseite; bild: "stift"; groesse: 18; text: "Widgets ändern"; onClicked: feld.aendern = true }
        Knopf { visible: !feld.wahl && !feld.bastler && !feld.liste && Widgets.rueckholbar !== ""; bild: "widerruf"; text: feld.sichtbar > 1 ? Widgets.rueckholbar + " zurückholen" : "Zurückholen"; onClicked: Widgets.zurueckholen() }
        Bildknopf { visible: feld.ordnen; bild: "zahnrad"; groesse: 18; text: "Für Experten"; onClicked: feld.bastler = true }
        Knopf { visible: feld.ordnen; bild: "liste"; text: feld.sichtbar > 1 ? "Verwalten" : ""; Accessible.name: "Widgets verwalten"; onClicked: feld.liste = true }
        Knopf { visible: feld.ordnen; bild: "plus"; text: feld.sichtbar > 1 ? "Widget hinzufügen" : "Neu"; onClicked: feld.wahl = true }
        Knopf { visible: feld.aendern || feld.unterseite; betont: true; text: feld.unterseite ? "Zurück" : "Fertig"; onClicked: feld.wahl ? feld.wahl = false : feld.bastler ? feld.bastler = false : feld.liste ? feld.liste = false : feld.aendern = false }
    }

    Rollfeld {
        id: rolle
        visible: !feld.unterseite
        Auftritt on opacity { id: kommt; running: false }
        onVisibleChanged: if (visible) kommt.restart()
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
        // Wer mehrere Zusammenstellungen hat, wechselt hier.
        Flow {
            id: reiter
            y: nadeltipp.visible ? nadeltipp.height + 12 : 0
            width: rolle.width - 12
            visible: feld.saetze.saetze.length > 1
            spacing: 6
            Repeater {
                model: feld.saetze.saetze.length
                Knopf {
                    required property int index
                    readonly property var d: feld.saetze.saetze[index] || ({ id: "", name: "", bild: "" })
                    padding: 6; leftPadding: 12; rightPadding: 12
                    bild: d.bild; text: d.name
                    betont: d.id === feld.saetze.satz
                    Accessible.role: Accessible.RadioButton
                    Accessible.checked: betont
                    onClicked: Widgets.waehleSatz(d.id)
                }
            }
        }
        Row {
            id: reihe
            y: (nadeltipp.visible ? nadeltipp.height + 12 : 0) + (reiter.visible ? reiter.height + 12 : 0)
            move: Transition { NumberAnimation { properties: "x"; duration: Thema.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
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
                        // Werden Karten höher oder kommen welche dazu, rücken die anderen weich nach.
                        move: Transition { enabled: !saeule.gezogen; NumberAnimation { properties: "y"; duration: Thema.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
                        add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Thema.dauer; easing.type: Easing.InOutQuad } }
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
        visible: !feld.unterseite && !feld.aendern && feld.benutzt === 0
        anchors.centerIn: parent
        spacing: 12
        Schrift { Layout.alignment: Qt.AlignHCenter; text: "Hier ist noch nichts."; color: Thema.neben }
        Knopf { Layout.alignment: Qt.AlignHCenter; betont: true; bild: "plus"; text: "Widget hinzufügen"; onClicked: { feld.aendern = true; feld.wahl = true; } }
    }

    WidgetListe {
        id: verwalten
        visible: feld.liste
        Auftritt on opacity { id: kommtListe; running: false }
        onVisibleChanged: if (visible) kommtListe.restart()
        anchors { left: parent.left; right: parent.right; top: kopf.bottom; bottom: parent.bottom; margins: 16; topMargin: 12; rightMargin: 6 }
        onEinstellen: kennung => { feld.liste = feld.aendern = false; feld.zeige(kennung, true); }
    }
    WidgetWahl {
        id: galerie
        visible: feld.wahl
        Auftritt on opacity { id: kommtWahl; running: false }
        onVisibleChanged: if (visible) { ort = feld.fuerTisch ? "tisch" : ""; kommtWahl.restart(); }
        anchors { left: parent.left; right: parent.right; top: kopf.bottom; bottom: parent.bottom; margins: 16; topMargin: 12 }
        onGewaehlt: art => {
            const neu = Widgets.neu(art);
            feld.wahl = false;
            if (ort !== "") { Widgets.docke(neu, ort); K.klappe_zu(); }
        }
    }

    ColumnLayout {
        id: allgemein
        readonly property var a: Widgets.allgemein
        readonly property int hoehe: implicitHeight
        visible: feld.bastler && !feld.wahl
        Auftritt on opacity { id: kommtBastler; running: false }
        onVisibleChanged: if (visible) kommtBastler.restart()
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
                Schrift { text: (r.was === "spalten" ? Math.round(schieber.value) : allgemein.a[r.was]) + " " + r.einheit; color: Thema.neben }
            }
            Schieber {
                id: schieber
                Layout.fillWidth: true
                Accessible.name: r.name
                // Weniger Spalten legen Widgets zusammen; das soll nicht schon beim Darüberfahren geschehen.
                onMoved: if (r.was !== "spalten") Widgets.allgemeinSetzen(r.was, Math.round(value))
                onPressedChanged: if (!pressed && r.was === "spalten") Widgets.allgemeinSetzen(r.was, Math.round(value))
                Keys.onReleased: if (r.was === "spalten") Widgets.allgemeinSetzen(r.was, Math.round(value))
                Binding on value { when: !schieber.pressed && !schieber.activeFocus; value: allgemein.a[r.was]; restoreMode: Binding.RestoreNone }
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
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Die Datei enthält auch Notizen, Aufgaben und eigene Termine, aber keine Passwörter. Was jedes Widget sonst noch kann, steht hinter seinem Zahnrad." }
    }
}
