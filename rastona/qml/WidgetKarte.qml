import QtQuick
import QtQuick.Layouts
import "Lage.js" as Lage

// Rahmen um jedes Widget: Überschrift, Einstellungen, Fehlertext und beim Ändern die Knöpfe zum Verschieben.
Item {
    id: karte
    required property var model
    required property int index
    required property var zeit
    required property int spalte
    property bool schreibtisch: false   // liegt außerhalb der Fläche hinter der Uhr: Größe und Platz sind frei
    property var halter: null           // wer es dort hinlegt (WidgetPlatz)
    property int festhoehe: 0           // 0: so hoch wie der Inhalt
    readonly property string kennung: model.id
    readonly property string art: model.art
    readonly property var o: model.o
    readonly property string name: o.name || info.name
    readonly property var daten: Widgets.daten[kennung] || ({})
    readonly property var info: Widgets.arten.find(a => a.art === art)
    property bool einstellen: false
    readonly property string merkwort: kennung + (schreibtisch ? "/tisch" : "")
    property bool fertig: false         // erst danach ist jede Änderung fließend
    onEinstellenChanged: if (fertig) { Widgets.merkeEinstellen(merkwort, einstellen); auftritt.restart(); rolle.contentY = 0; }
    Component.onCompleted: { einstellen = Widgets.stelltEin(merkwort); eingewoehnt.start(); }
    Timer { id: eingewoehnt; interval: 250; onTriggered: karte.fertig = true }
    // Der Inhalt blendet ein, wenn er wechselt. Der alte weicht sofort, sonst lägen beide übereinander.
    NumberAnimation { id: auftritt; target: blatt; property: "opacity"; from: .1; to: 1; duration: Thema.dauer; easing.type: Easing.InOutQuad }
    // Kurz aufleuchten, damit man ein neues Widget gleich findet
    function leuchte() { licht.restart(); }
    // So viel lässt der Inhalt oben rechts frei für Nadel, Zahnrad und Löschen.
    readonly property bool angedockt: o.immer && o.ebene === "platz"
    readonly property int knopfplatz: 30 + (Widgets.allgemein.festgestellt ? 0 : 34) + (angedockt ? 0 : 34)
    readonly property var selbst: karte
    property bool gezogen: false
    readonly property var inhalt: lader.item
    readonly property color text: inhalt && inhalt.eigeneFarbe ? "#ffffff" : Thema.text
    readonly property color neben: inhalt && inhalt.eigeneFarbe ? "#e4eaf2" : Thema.neben
    Keys.onMenuPressed: menue()
    // Dasselbe Menü hinter der Uhr, auf dem Schreibtisch und angedockt
    function menue() {
        const i = kennung, tisch = halter !== null, ort = !o.immer ? "" : o.ebene === "platz" ? (o.oben ? "oben" : o.ecke[0] === "l" ? "links" : "rechts") : o.ebene, p = K.mausort(), b = JSON.parse(Widgets.bestand);
        K.menueGezeigt({ bleibt: !tisch, zeilen: [
            { name: "Einstellen", bild: "zahnrad", haken: einstellen, tun: () => einstellen = !einstellen },
            { name: "Verdoppeln", bild: "doppelt", tun: () => Widgets.verdopple(i) },
            ...(tisch ? [] : [{ name: "Widgets verschieben", bild: "stift", tun: () => zeit.aendern = true }]),
            { trenner: true },
            { name: K.allein ? "Nur in der Übersicht zeigen" : "Nur hinter der Uhr zeigen", bild: "uhr", haken: ort === "", tun: () => Widgets.docke(i, "") },
            { name: "Hinter den Fenstern", bild: "stapel", haken: ort === "tisch", tun: () => Widgets.docke(i, "tisch") },
            { name: "Immer im Vordergrund", bild: "fenster", haken: ort === "vorn", tun: () => Widgets.docke(i, "vorn") },
            { name: "Am linken Rand, Fenster daneben", bild: "zurueck", haken: ort === "links", tun: () => Widgets.docke(i, "links") },
            { name: "Am rechten Rand, Fenster daneben", bild: "vor", haken: ort === "rechts", tun: () => Widgets.docke(i, "rechts") },
            { name: "Am oberen Rand, Fenster darunter", bild: "hoch", haken: ort === "oben", tun: () => Widgets.docke(i, "oben") },
            { trenner: true },
            ...(o.immer ? Widgets.schirme.map(s => ({ name: s.text, bild: "monitor", haken: s.name === Widgets.schirmVon(i), tun: () => Widgets.aufSchirm(i, s.name) })) : []),
            ...(o.immer && Widgets.schirme.length ? [{ trenner: true }] : []),
            ...(b.saetze.length > 1 ? [{ name: "Zusammenstellung", bild: "stapel", unter: b.saetze.map(s => ({ name: s.name, bild: s.bild, haken: s.id === b.satz, tun: () => Widgets.waehleSatz(s.id) })) }] : []),
            { name: "Größe wieder von allein", bild: "widerruf", aktiv: o.immer && (o.kbreite > 0 || o.khoehe > 0), tun: () => Widgets.lege(i, { kbreite: 0, khoehe: 0 }) },
            ...(ort === "links" || ort === "rechts" || ort === "oben" ? [{ name: "Widgets am Rand verstecken", bild: "randleiste", tun: () => K.tue("randwidgets") }] : []),
            { name: "Alle Widgets festhalten", bild: "schloss", haken: Widgets.allgemein.festgestellt, tun: () => Widgets.allgemeinSetzen("festgestellt", !Widgets.allgemein.festgestellt) },
            { name: "Widget hinzufügen …", bild: "plus", tun: () => tisch ? Widgets.waehleFuerTisch() : zeit.wahl = true },
            { trenner: true },
            { name: "Widget löschen", bild: "muell", tun: () => Widgets.weg(i) }] }, p.x, p.y);
    }
    function setze(was, wert) { Widgets.setze(kennung, was, wert); }

    // Wohin mit dem Platz, wenn jemand das Widget größer zieht? „bild“ vergrößert alles, „raum“ füllt den Inhalt aus, „liste“ zeigt mehr Einträge.
    readonly property bool wieBild: schreibtisch && info.waechst === "bild" && !einstellen
    readonly property int bildbreite: Widgets.allgemein.breite - 24
    readonly property real vergroesserung: {
        const z = schreibtisch ? o.zoom / 100 : 1;
        if (!wieBild) return z;
        const b = (width - 24) / bildbreite;
        // „Vergrößern“ macht hier das Widget breiter (WidgetPlatz). Größer als seine Fläche darf der Inhalt nie werden, sonst wäre er abgeschnitten.
        return Math.min(1, z) * Math.max(.3, festhoehe ? Math.min(b, (festhoehe - 24) / Math.max(innen.implicitHeight, 1)) : b);
    }
    readonly property bool viel: festhoehe > 0 && info.waechst === "liste" && !einstellen
    readonly property int raum: festhoehe > 0 && info.waechst === "raum" && !einstellen ? (festhoehe - 24) / vergroesserung - (kopfzeile.visible ? 32 : 0) : 0
    readonly property int inhaltshoehe: Math.ceil(innen.implicitHeight * vergroesserung) + 24

    readonly property int zielhoehe: festhoehe || inhaltshoehe
    // Nur außerhalb der Uhr-Fläche: der Platz in Bildschirmpunkten. Dort gleitet auch die ganze Karte.
    property rect platzziel: Qt.rect(0, 0, width, zielhoehe)
    property alias gleiter: gleiter
    property bool fensterweise: false   // hat ein eigenes Fenster, das die Bewegung selbst macht
    Gleiter { id: gleiter; ziel: karte.platzziel; an: karte.fertig && !karte.gezogen; weit: karte.schreibtisch ? 900 : 1e6 }

    height: zielhoehe
    z: gezogen ? 10 : 0

    // Auf dem Schreibtisch liegt die Karte direkt auf dem Bild und braucht einen dichten Grund.
    Rectangle { visible: karte.schreibtisch; anchors.fill: flaeche; radius: flaeche.radius; color: Qt.alpha(Thema.grund, karte.o.deckkraft / 100) }
    Rectangle {
        id: flaeche
        width: gleiter.ist.width
        height: gleiter.ist.height
        transform: Translate { x: karte.fensterweise ? 0 : gleiter.ist.x - karte.platzziel.x; y: karte.fensterweise ? 0 : gleiter.ist.y - karte.platzziel.y }
        radius: Math.min(Thema.radius, 14)
        color: karte.gezogen ? Qt.tint(Thema.grund, Qt.alpha(Thema.akzent, .3)) : o.farbe ? Qt.alpha(o.farbe, .38) : Qt.alpha(Thema.text, .06)
        gradient: karte.inhalt && karte.inhalt.verlauf && !karte.gezogen ? karte.inhalt.verlauf : null
        border.width: karte.zeit.aendern || Thema.kontrast ? 1 : 0
        border.color: Qt.alpha(karte.gezogen ? Thema.akzent : Thema.text, karte.gezogen ? 1 : .25)
        clip: gleiter.laeuft
        HoverHandler { id: maus }
        Rectangle {
            anchors.fill: parent
            radius: flaeche.radius
            color: Qt.alpha(Thema.akzent, .25)
            border.width: 2; border.color: Thema.akzent
            opacity: 0
            SequentialAnimation on opacity { id: licht; running: false; NumberAnimation { to: 1; duration: 150 } PauseAnimation { duration: 700 } NumberAnimation { to: 0; duration: 600 } }
        }

        // Auf dem Schreibtisch lässt sich ein Widget überall anfassen, wo kein Knopf ist.
        Loader { anchors.fill: parent; active: karte.halter !== null; sourceComponent: WidgetGriff { karte: selbst; halter: selbst.halter } }
        MouseArea { anchors.fill: parent; enabled: karte.halter === null; acceptedButtons: Qt.RightButton; onClicked: karte.menue() }

        Flickable {
            id: rolle
            // Gleich so groß wie am Ende. Was noch übersteht, schneidet die Fläche ab.
            width: karte.width
            height: karte.zielhoehe
            interactive: false
            clip: karte.festhoehe > 0
            contentWidth: width
            contentHeight: karte.inhaltshoehe
            readonly property bool zuLang: karte.festhoehe > 0 && contentHeight > height + 2
            onZuLangChanged: if (!zuLang) contentY = 0
            WheelHandler { enabled: rolle.zuLang; onWheel: rad => rolle.contentY = Math.max(0, Math.min(rolle.contentHeight - rolle.height, rolle.contentY - rad.angleDelta.y / 2)) }
            ColumnLayout {
                id: innen
                x: karte.wieBild ? (rolle.width - width * scale) / 2 : 12
                y: karte.wieBild && karte.festhoehe ? Math.max(12, (rolle.height - implicitHeight * scale) / 2) : 12
                width: karte.wieBild ? karte.bildbreite : (rolle.width - 24) / scale
                scale: karte.vergroesserung
                transformOrigin: Item.TopLeft
                spacing: 8
                RowLayout {
                    visible: karte.zeit.aendern
                    spacing: 0
                    Item {
                        Layout.fillWidth: true
                        implicitHeight: 28
                        RowLayout {
                            anchors.fill: parent
                            spacing: 8
                            Bild { Layout.preferredWidth: 16; Layout.preferredHeight: 16; zeichen: karte.info.bild; farbe: karte.text }
                            Schrift { Layout.fillWidth: true; text: karte.name; font.weight: Font.DemiBold; elide: Text.ElideRight; color: karte.text }
                        }
                        MouseArea {
                            id: griff
                            property point start
                            property bool draussen: false       // über dem Schreibtisch: Dort bleibt es liegen
                            anchors.fill: parent
                            cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                            preventStealing: true
                            function mitte() { return flaeche.mapToItem(null, flaeche.width / 2, 20); }
                            onPressed: e => start = Qt.point(e.x, e.y)
                            onPositionChanged: e => {
                                if (!karte.gezogen && Math.abs(e.x - start.x) + Math.abs(e.y - start.y) < 6) return;
                                karte.gezogen = true;
                                flaeche.x += e.x - start.x;
                                flaeche.y += e.y - start.y;
                                const m = mitte(), z = karte.zeit.ort(karte.kennung, m.x, m.y);
                                karte.zeit.ueber = z ? z.spalte : -1;
                                draussen = !karte.zeit.drin(m.x, m.y);
                                const p = K.mausort();
                                K.zeigeKante(draussen ? { x: p.x - 60, y: p.y - 20, width: Widgets.allgemein.breite, height: flaeche.height } : null);
                            }
                            onCanceled: ende(null)
                            onReleased: {
                                const m = mitte(), p = K.mausort();
                                const s = Lage.schirmVon(p.x, p.y, K.lage.tisch, K.lage.schirmnr), rand = Lage.randVon(null, p, s, K.lage.tisch);
                                if (draussen && rand) Widgets.dockeBei(karte.kennung, rand, s.name, null);
                                else if (draussen) Widgets.lege(karte.kennung, Object.assign({ ebene: "tisch" }, Lage.ecke(Qt.rect(p.x - 60, p.y - 20, Widgets.allgemein.breite, flaeche.height), K.lage.tisch, K.lage.schirmnr)));
                                ende(karte.gezogen ? karte.zeit.ort(karte.kennung, m.x, m.y) : null);
                            }
                            function ende(ziel) {
                                karte.gezogen = draussen = false;
                                K.zeigeKante(null);
                                karte.zeit.ueber = -1;
                                flaeche.x = 0;
                                flaeche.y = 0;
                                if (ziel) Widgets.verschiebe(karte.kennung, ziel.spalte, ziel.platz);
                            }
                        }
                    }
                    // Pfeile für alle, die nicht ziehen möchten; sie erscheinen, wenn Maus oder Tastatur da sind.
                    RowLayout {
                        id: pfeile
                        spacing: 0
                        opacity: maus.hovered || children.length && Array.from(children).some(k => k.activeFocus) ? 1 : 0
                        Bildknopf { visible: karte.spalte > 0; farbe: karte.text; bild: "zurueck"; groesse: 14; padding: 6; text: "Nach links"; onClicked: Widgets.verschiebe(karte.kennung, karte.spalte - 1, karte.index) }
                        Bildknopf { visible: karte.index > 0; farbe: karte.text; bild: "hoch"; groesse: 14; padding: 6; text: "Nach oben"; onClicked: Widgets.verschiebe(karte.kennung, karte.spalte, karte.index - 1) }
                        Bildknopf { visible: karte.index < karte.zeit.anzahl[karte.spalte] - 1; farbe: karte.text; bild: "runter"; groesse: 14; padding: 6; text: "Nach unten"; onClicked: Widgets.verschiebe(karte.kennung, karte.spalte, karte.index + 1) }
                        Bildknopf { visible: karte.spalte < Widgets.allgemein.spalten - 1; farbe: karte.text; bild: "vor"; groesse: 14; padding: 6; text: "Nach rechts"; onClicked: Widgets.verschiebe(karte.kennung, karte.spalte + 1, karte.index) }
                    }
                    Bildknopf { farbe: karte.text; bild: "nadel"; groesse: 14; padding: 6; opacity: karte.o.immer ? 1 : .75; text: karte.o.immer ? "Vom Schreibtisch nehmen" : "Auf den Schreibtisch legen"; onClicked: Widgets.docke(karte.kennung, karte.o.immer ? "" : "tisch") }
                    Bildknopf { farbe: karte.text; bild: "zu"; groesse: 14; padding: 6; text: "Widget löschen"; onClicked: Widgets.weg(karte.kennung) }
                }
                RowLayout {
                    id: kopfzeile
                    visible: !karte.zeit.aendern && titel.text !== ""
                    spacing: 6
                    Layout.preferredHeight: 24
                    Schrift {
                        id: titel
                        Layout.fillWidth: true
                        text: karte.einstellen ? karte.name + " einstellen" : karte.o.name || (karte.inhalt ? karte.inhalt.titel : "")
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                        color: karte.text
                    }
                    Item { visible: zahnrad.visible; implicitWidth: 26 + (Widgets.allgemein.festgestellt ? 0 : 34) + (nadel.visible ? 34 : 0); implicitHeight: 1 }
                }
                ColumnLayout {
                    id: blatt
                    spacing: 8
                    Loader {
                        id: lader
                        Layout.fillWidth: true
                        visible: !karte.einstellen || karte.info.einstellbar
                        Component.onCompleted: setSource("W" + karte.art[0].toUpperCase() + karte.art.slice(1) + ".qml", { karte: karte })
                    }
                    Schrift {
                        visible: text !== "" && !karte.einstellen && !(karte.inhalt && karte.inhalt.eigeneFehler)
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        font.pixelSize: 12
                        color: karte.neben
                        text: karte.daten.fehler || karte.daten.warnung || ""
                    }
                    Loader { Layout.fillWidth: true; visible: active; active: karte.einstellen; sourceComponent: WidgetMehr { karte: selbst } }
                }
            }
        }
        Rectangle {
            visible: rolle.zuLang && maus.hovered
            anchors { right: parent.right; rightMargin: 3 }
            y: 4 + (rolle.height - 8 - height) * rolle.contentY / Math.max(1, rolle.contentHeight - rolle.height)
            width: 4; radius: 2
            height: Math.max(20, rolle.height * rolle.height / rolle.contentHeight)
            color: Qt.alpha(karte.text, .4)
        }
        // Die Kanten zum Größerziehen liegen über dem Inhalt, dort ist ohnehin nur der Rand.
        Loader {
            anchors.fill: parent
            active: karte.halter !== null && !karte.einstellen
            sourceComponent: Item {
                Repeater {
                    model: ["l", "r", "o", "u", "lo", "ro", "lu", "ru"]
                    WidgetGriff {
                        required property string modelData
                        readonly property bool eck: seiten.length === 2
                        karte: selbst; halter: selbst.halter
                        seiten: modelData
                        width: eck ? 14 : seiten === "l" || seiten === "r" ? 6 : parent.width
                        height: eck ? 14 : seiten === "o" || seiten === "u" ? 6 : parent.height
                        x: seiten.includes("r") ? parent.width - width : 0
                        y: seiten.includes("u") ? parent.height - height : 0
                    }
                }
                // Drei Striche in der Ecke zeigen, dass man hier ziehen kann.
                Repeater {
                    model: maus.hovered && !Widgets.allgemein.festgestellt ? [4, 8, 12] : []
                    Rectangle { required property int modelData; x: parent.width - 4 - modelData; y: parent.height - 5; width: modelData * 1.41; height: 1.5; color: Qt.alpha(karte.text, .5); rotation: -45; transformOrigin: Item.Left; antialiasing: true }
                }
            }
        }
        Bildknopf {
            id: nadel
            readonly property bool vorn: karte.o.immer && karte.o.ebene !== "tisch"
            visible: zahnrad.visible && !karte.einstellen && !karte.angedockt && (maus.hovered || activeFocus || zahnrad.activeFocus)
            anchors { right: zahnrad.left; top: parent.top; topMargin: 8 }
            farbe: vorn ? Thema.akzent : karte.text
            bild: "nadel"
            groesse: 16
            padding: 7
            text: vorn ? "Wieder hinter die Fenster" : "Immer im Vordergrund"
            onClicked: Widgets.docke(karte.kennung, vorn ? "tisch" : "vorn")
        }
        Bildknopf {
            id: zahnrad
            visible: !karte.zeit.aendern
            opacity: maus.hovered || activeFocus || loeschen.activeFocus || karte.einstellen ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
            // Sein Platz bleibt immer gleich, damit beim Zeigen darauf nicht plötzlich „Löschen“ unter der Maus liegt.
            anchors { right: parent.right; top: parent.top; topMargin: 8; rightMargin: Widgets.allgemein.festgestellt ? 8 : 42 }
            farbe: karte.text
            bild: karte.einstellen ? "haken" : "zahnrad"
            groesse: 16
            padding: 7
            text: karte.einstellen ? "Fertig" : "Einstellen"
            onClicked: karte.einstellen = !karte.einstellen
        }
        // Auf dem Schreibtisch nur zu sehen, wenn die Maus oder die Tastatur da ist. Ein Versehen macht „Zurückholen“ ungeschehen.
        Bildknopf {
            id: loeschen
            visible: zahnrad.visible && !karte.einstellen && !karte.gezogen && !Widgets.allgemein.festgestellt && (zahnrad.opacity > 0 || activeFocus)
            opacity: zahnrad.opacity
            anchors { right: parent.right; top: parent.top; margins: 8 }
            farbe: karte.text
            bild: "zu"
            groesse: 16
            padding: 7
            text: "Widget löschen"
            onClicked: Widgets.weg(karte.kennung)
        }
    }
}
