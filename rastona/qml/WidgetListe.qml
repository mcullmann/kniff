import QtQuick
import QtQuick.Layouts

// „Widgets verwalten“: alles auf einen Blick, statt jedes einzelne aufzusuchen. Die Daten liefert widgetlager.py.
Rollfeld {
    id: feld
    readonly property var b: JSON.parse(Widgets.bestand)
    readonly property int hoehe: Math.min(Math.max(inhalt.implicitHeight, 300), 720)
    readonly property var orte: [["", K.allein ? "Nur in der Übersicht" : "Nur hinter der Uhr"], ["tisch", "Auf dem Schreibtisch"], ["vorn", "Immer im Vordergrund"], ["links", "Am linken Rand"], ["rechts", "Am rechten Rand"], ["oben", "Am oberen Rand"]]
    // Fertige Mischungen für den Anfang
    readonly property var mischungen: [["Wie jetzt", "doppelt", "kopie"], ["Leer", "blatt", ""], ["Familie", "haus", "kalender,wetter,einkauf,dran,essen,muell"], ["Schule", "zeitung", "stundenplan,hausaufgaben,karten,konzentration,rechnen"],
        ["Büro", "chip", "termine,aufgaben,arbeitszeit,dateien,notiz,ordner"], ["Spielen", "spielgeraet", "rechner,musik,stoppuhr,punkte,zubehoer"], ["Technik", "terminal", "rechner,netz,server,dienste,ordnung,fresser"]]
    signal einstellen(string kennung)
    function art(a) { return Widgets.arten.find(x => x.art === a) || ({ name: "", bild: "info" }); }
    function name(w) { return w.name || art(w.art).name; }
    function ort(w) { return !w.immer ? "" : w.ebene !== "platz" ? w.ebene : w.oben ? "oben" : w.ecke[0] === "l" ? "links" : "rechts"; }
    contentWidth: availableWidth
    component Kopf: Schrift { Layout.topMargin: 8; font.weight: Font.DemiBold }
    component Klein: Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben }
    component Reihe: RowLayout {
        property var w
        spacing: 9
        Bild { Layout.preferredWidth: 18; Layout.preferredHeight: 18; zeichen: feld.art(parent.w.art).bild }
        Schrift { Layout.fillWidth: true; text: feld.name(parent.w); elide: Text.ElideRight }
    }
    ColumnLayout {
        id: inhalt
        width: feld.availableWidth - 10
        spacing: 6

        Kopf { Layout.topMargin: 0; text: "Zusammenstellungen" }
        Klein { text: "Zum Beispiel eine für die Schule und eine für daheim. Oben über den Widgets wechselst du mit einem Klick. Was in den Widgets steht, bleibt überall gleich." }
        Repeater {
            model: feld.b.saetze.length
            RowLayout {
                id: s
                required property int index
                readonly property var d: feld.b.saetze[index] || ({ id: "", name: "", bild: "" })
                readonly property bool hier: d.id === feld.b.satz
                spacing: 8
                Bild { Layout.preferredWidth: 18; Layout.preferredHeight: 18; zeichen: s.d.bild }
                Eingabe { Layout.fillWidth: true; topPadding: 5; bottomPadding: 5; Accessible.name: "Name der Zusammenstellung"; Component.onCompleted: text = s.d.name; onEditingFinished: if (text.trim() !== s.d.name) Widgets.nenneSatz(s.d.id, text) }
                Knopf { padding: 5; bild: s.hier ? "haken" : ""; text: s.hier ? "Wird gezeigt" : "Zeigen"; betont: s.hier; onClicked: Widgets.waehleSatz(s.d.id) }
                Sicher { text: s.d.name + " löschen"; onJa: Widgets.satzWeg(s.d.id) }
            }
        }
        Klein { visible: feld.b.saetze.length < 12; text: "Neu anlegen:" }
        Flow {
            visible: feld.b.saetze.length < 12
            Layout.fillWidth: true
            spacing: 6
            Repeater { model: feld.mischungen; Knopf { required property var modelData; padding: 5; bild: modelData[1]; text: modelData[0]; onClicked: Widgets.neuerSatz(modelData[2] === "kopie" ? "Neu" : modelData[0], modelData[1], modelData[2]) } }
        }

        Kopf { visible: feld.b.da.length > 0; text: feld.b.saetze.length > 1 ? "Widgets in dieser Zusammenstellung" : "Alle Widgets" }
        Repeater {
            model: feld.b.da.length
            Reihe {
                id: r
                required property int index
                w: feld.b.da[index] || ({ id: "", art: "", name: "", immer: false, ebene: "", ecke: "" })
                Auswahl {
                    Layout.preferredWidth: 190
                    Accessible.name: feld.name(r.w) + ": wo es liegt"
                    model: feld.orte.map(o => o[1])
                    currentIndex: feld.orte.findIndex(o => o[0] === feld.ort(r.w))
                    onActivated: i => Widgets.docke(r.w.id, feld.orte[i][0])
                }
                Bildknopf { bild: "zahnrad"; groesse: 15; padding: 6; text: feld.name(r.w) + " einstellen"; onClicked: feld.einstellen(r.w.id) }
                Bildknopf { bild: "doppelt"; groesse: 15; padding: 6; text: feld.name(r.w) + " verdoppeln"; onClicked: Widgets.verdopple(r.w.id) }
                Bildknopf { bild: "zu"; groesse: 15; padding: 6; text: feld.name(r.w) + " löschen"; onClicked: Widgets.weg(r.w.id) }
            }
        }

        Kopf { visible: feld.b.lager.length > 0; text: "Nur in anderen Zusammenstellungen" }
        Repeater {
            model: feld.b.lager.length
            Reihe { id: l; required property int index; w: feld.b.lager[index] || ({ id: "", art: "", name: "" }); Knopf { padding: 5; text: "Hier auch zeigen"; onClicked: Widgets.ausDemKorb(l.w.id) } }
        }

        RowLayout {
            visible: feld.b.korb.length > 0
            Layout.topMargin: 8
            Schrift { Layout.fillWidth: true; text: "Papierkorb"; font.weight: Font.DemiBold }
            Knopf { id: leeren; property bool fragt: false; padding: 5; betont: fragt; text: fragt ? "Wirklich alles löschen?" : "Jetzt leeren"; onClicked: { if (fragt) Widgets.leereKorb(); fragt = !fragt; } Timer { running: leeren.fragt; interval: 4000; onTriggered: leeren.fragt = false } }
        }
        Klein { visible: feld.b.korb.length > 0; text: "Gelöschte Widgets bleiben hier 30 Tage, samt allem, was darin stand." }
        Repeater {
            model: feld.b.korb.length
            Reihe {
                id: k
                required property int index
                w: feld.b.korb[index] || ({ id: "", art: "", name: "", am: 0 })
                Schrift { text: new Date(k.w.am * 1000).toLocaleDateString(Qt.locale("de_DE"), "d. MMM"); font.pixelSize: 12; color: Thema.neben }
                Knopf { padding: 5; bild: "widerruf"; text: "Zurückholen"; onClicked: Widgets.ausDemKorb(k.w.id) }
            }
        }
    }
}
