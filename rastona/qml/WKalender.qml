import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: ""
    readonly property var zeit: karte.zeit
    readonly property bool wochen: karte.o.wochen
    property date monat: new Date()
    property string gewaehlt: zeit.heute
    property bool neu: false
    readonly property bool hier: monat.getFullYear() === zeit.jetzt.getFullYear() && monat.getMonth() === zeit.jetzt.getMonth()
    function aufHeute() { monat = new Date(); gewaehlt = zeit.heute; }
    // Nach Mitternacht springt der Kalender mit, wenn er auf dem alten Tag stand.
    property string letztes: ""
    readonly property string tagHeute: zeit.heute
    onTagHeuteChanged: { if (letztes === gewaehlt || letztes === "") { if (!neu) aufHeute(); } letztes = tagHeute; }
    readonly property bool sonntag: karte.o.sonntag
    property string alt: ""             // Kennung des Termins, der gerade geändert wird
    // Erster Tag der Woche, in der der Monat beginnt; bei weniger als sechs Zeilen beginnt das Bild mit dieser Woche
    readonly property date anfang: {
        const heute = monat.getFullYear() === zeit.jetzt.getFullYear() && monat.getMonth() === zeit.jetzt.getMonth();
        const e = new Date(monat.getFullYear(), monat.getMonth(), 1), t = karte.o.zeilen < 5 && heute ? Worte.ausSchluessel(zeit.heute) : e;
        if (t !== e) return new Date(t.getFullYear(), t.getMonth(), t.getDate() - (t.getDay() + (sonntag ? 0 : 6)) % 7);
        return new Date(e.getFullYear(), e.getMonth(), 1 - (e.getDay() + (sonntag ? 0 : 6)) % 7);
    }
    readonly property color rot: Thema.text.hslLightness > .5 ? "#ff8f80" : "#b3261e"
    spacing: 6
    function blaettere(um) { monat = new Date(monat.getFullYear(), monat.getMonth() + um, 1); }
    function eintragen() {
        const u = Worte.uhrzeit(uhr.text);
        if (u === null || was.text.trim() === "") {
            return;
        }
        Widgets.terminSetzen(alt, erster || gewaehlt, u, was.text, wie.paare[wie.currentIndex].kennung);
        schliesse();
    }
    property string erster: ""          // erster Tag eines wiederkehrenden Termins
    function schliesse() {
        was.text = uhr.text = alt = erster = "";
        wie.currentIndex = 0;
        neu = false;
    }
    function bearbeite(t) {
        alt = t.eigen;
        erster = t.erster;
        was.text = t.titel;
        uhr.text = t.uhr;
        wie.currentIndex = Math.max(0, wie.paare.findIndex(p => p.kennung === t.wieder));
        neu = true;
        was.forceActiveFocus();
    }
    onGewaehltChanged: if (alt) schliesse()
    Connections { target: feld.zeit; function onBlaettere(um) { if (!feld.karte.einstellen) feld.blaettere(um); } }

    RowLayout {
        visible: !feld.karte.einstellen
        spacing: 0
        Layout.rightMargin: feld.karte.knopfplatz
        Schrift {
            Layout.fillWidth: true
            text: Qt.locale("de_DE").standaloneMonthName(feld.monat.getMonth()) + " " + feld.monat.getFullYear()     // eigene Form für den Monat allein: polnisch „grudzień“, nicht „grudnia“
            font.weight: Font.DemiBold
            font.pixelSize: 16
            MouseArea { anchors.fill: parent; onClicked: feld.aufHeute() }
        }
        Knopf { visible: !feld.hier || feld.gewaehlt !== feld.tagHeute; padding: 4; leftPadding: 8; rightPadding: 8; text: "Heute"; onClicked: feld.aufHeute() }
        Bildknopf { bild: "zurueck"; groesse: 16; padding: 6; text: "Voriger Monat"; onClicked: feld.blaettere(-1) }
        Bildknopf { bild: "vor"; groesse: 16; padding: 6; text: "Nächster Monat"; onClicked: feld.blaettere(1) }
    }
    GridLayout {
        visible: !feld.karte.einstellen
        columns: feld.wochen ? 8 : 7
        rowSpacing: 1
        columnSpacing: 1
        Repeater {
            model: (feld.wochen ? [""] : []).concat(feld.sonntag ? ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"] : ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"])
            Schrift { required property string modelData; Layout.fillWidth: true; Layout.preferredWidth: 1; text: modelData; color: Thema.neben; font.pixelSize: 13; horizontalAlignment: Text.AlignHCenter }
        }
        Repeater {
            model: feld.karte.o.zeilen * (feld.wochen ? 8 : 7)
            Item {
                id: zelle
                required property int index
                readonly property bool nummer: feld.wochen && index % 8 === 0
                readonly property int nr: feld.wochen ? Math.floor(index / 8) * 7 + Math.max(index % 8 - 1, 0) : index
                readonly property date tag: new Date(feld.anfang.getFullYear(), feld.anfang.getMonth(), feld.anfang.getDate() + nr)
                readonly property string s: Worte.schluessel(tag)
                readonly property bool frei: termine.some(t => t.kalender === "Feiertage")
                readonly property bool ist: !nummer && s === feld.zeit.heute
                readonly property bool wahl: !nummer && s === feld.gewaehlt
                readonly property var termine: nummer ? [] : feld.zeit.nachTag[s] || []
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: 34
                Accessible.role: nummer ? Accessible.StaticText : Accessible.Button
                Accessible.name: nummer ? "Woche " + Worte.woche(tag) : tag.toLocaleDateString(Qt.locale("de_DE"), "d. MMMM") + (termine.length ? ", " + termine.length + " Termine" : "")
                Accessible.onPressAction: if (!nummer) feld.gewaehlt = s
                Rectangle {
                    visible: !zelle.nummer
                    anchors.fill: parent
                    radius: Thema.ecke
                    color: zelle.ist ? Thema.akzent : Qt.alpha(Thema.text, zeiger.containsMouse ? .1 : 0)
                    border.width: zelle.wahl ? 2 : 0
                    border.color: zelle.ist ? Thema.text : Thema.akzent
                }
                Schrift {
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: punkte.count ? 5 : Math.round((parent.height - height) / 2)
                    text: zelle.nummer ? Worte.woche(new Date(zelle.tag.getFullYear(), zelle.tag.getMonth(), zelle.tag.getDate() + (feld.sonntag ? 1 : 0))) : zelle.tag.getDate()
                    font.pixelSize: zelle.nummer ? 12 : 14
                    color: zelle.ist ? Thema.akzenttext : zelle.nummer ? Thema.neben : zelle.frei ? feld.rot : Thema.text
                    opacity: zelle.nummer || zelle.tag.getMonth() === feld.monat.getMonth() ? 1 : .4
                }
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 25
                    spacing: 2
                    Repeater {
                        id: punkte
                        model: zelle.termine.filter(t => t.kalender !== "Feiertage").slice(0, 4)
                        Rectangle { required property var modelData; width: 5; height: 5; radius: 3; color: zelle.ist ? Thema.akzenttext : modelData.farbe || Thema.akzent }
                    }
                }
                MouseArea { id: zeiger; anchors.fill: parent; enabled: !zelle.nummer; hoverEnabled: true; onClicked: feld.gewaehlt = zelle.s; onDoubleClicked: feld.neu = true }
            }
        }
    }
    RowLayout {
        visible: !feld.karte.einstellen
        Schrift { Layout.fillWidth: true; text: Worte.tagname(feld.gewaehlt, feld.zeit.jetzt); font.weight: Font.DemiBold; elide: Text.ElideRight }
        Bildknopf {
            bild: feld.neu ? "zu" : "plus"
            groesse: 15
            padding: 6
            text: feld.neu ? "Abbrechen" : "Termin eintragen"
            onClicked: { if (feld.neu) feld.schliesse(); else { feld.neu = true; was.forceActiveFocus(); } }
        }
    }
    ColumnLayout {
        visible: feld.neu && !feld.karte.einstellen
        spacing: 6
        RowLayout {
            Eingabe { id: was; Layout.fillWidth: true; placeholderText: "Was ist los?"; onAccepted: feld.eintragen() }
            Eingabe { id: uhr; Layout.preferredWidth: 84; placeholderText: "15:30"; Accessible.name: "Uhrzeit, darf leer bleiben"; onAccepted: feld.eintragen() }
        }
        RowLayout {
            Auswahl {
                id: wie
                Layout.fillWidth: true
                readonly property var paare: [{ kennung: "", text: "Einmal" }, { kennung: "woche", text: "Jede Woche" }, { kennung: "monat", text: "Jeden Monat" }, { kennung: "jahr", text: "Jedes Jahr" }]
                Accessible.name: "Wie oft"
                model: paare
                textRole: "text"
            }
            Knopf { text: feld.alt ? "Ändern" : "Eintragen"; betont: true; enabled: was.text.trim() !== "" && Worte.uhrzeit(uhr.text) !== null; onClicked: feld.eintragen() }
        }
    }
    KalenderTipp { karte: feld.karte }
    Schrift { visible: !feld.karte.einstellen && !feld.neu && tagesliste.count === 0; text: "Nichts eingetragen."; color: Thema.neben }
    Repeater {
        id: tagesliste
        model: feld.karte.einstellen ? [] : feld.zeit.nachTag[feld.gewaehlt] || []
        Terminzeile { required property var modelData; t: modelData; tag: feld.gewaehlt; aenderbar: true; onAendern: feld.bearbeite(modelData); Layout.fillWidth: true }
    }
    ColumnLayout {
        visible: feld.karte.einstellen
        Umschalter { text: "Nummern der Wochen"; checked: feld.karte.o.wochen; onToggled: feld.karte.setze("wochen", checked) }
        Loader { Layout.fillWidth: true; active: feld.karte.einstellen; sourceComponent: KalenderListe {} }
    }
}
