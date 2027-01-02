import QtQuick
import QtQuick.Layouts
import ".."

// Die erste Seite nach dem Anmelden: Jeder sucht sich aus, was er braucht, und kann sie für immer abwählen.
Item {
    id: start
    property string du: ""
    property var kurse: ({})
    readonly property var pc: kurse.computer || ({ fertig: 0, kapitel: 0 })
    readonly property var netz: kurse.netz || ({ fertig: 0, kapitel: 0 })
    readonly property var ki: kurse.ki || ({ fertig: 0, kapitel: 0 })
    property int anleitungen: 0
    signal wahl(string ansicht)
    function waehle() { if (gross.felder.count) gross.felder.itemAt(0).forceActiveFocus(); }
    readonly property var wege: [
        { ansicht: "neu", bild: "stern", name: "Ich bin neu am Computer",
          text: Schule.an || !pc.fertig ? "Maus, Tastatur, Fenster, Internet: Ich zeige dir alles von Anfang an." : stand(pc) },
        { ansicht: "anleitungen", bild: "tipp", name: "Ich kenne Computer, aber nicht Rastona",
          text: Anfang.gelesen.length ? Anfang.gelesen.length + " von " + anleitungen + " Anleitungen angesehen." : anleitungen + " kurze Anleitungen zu allem, was hier besonders ist." },
        { ansicht: "netz", bild: "schild", name: "Sicher im Internet", text: Schule.an || !netz.fertig ? "Was ist echt, was ist Betrug? Übe es hier, ganz ohne Gefahr." : stand(netz) },
        { ansicht: "ki", bild: "ki", name: "KI-Führerschein", text: Schule.an || !ki.fertig ? "Täuschend echte Fallen mit KI, auch für Erfahrene. Dich legt keiner rein? Probier es aus." : stand(ki) },
        { ansicht: "einrichten", bild: "zahnrad", name: "Computer einrichten", text: "Aussehen, WLAN und die ersten Tasten. Das dauert zwei Minuten." },
        { ansicht: "woerter", bild: "lupe", name: "Wie heißt das?", text: "Ein Wort nachschlagen, zum Beispiel „Browser“ oder „Taskleiste“." },
        { ansicht: "klasse", bild: "person", name: "Für die Schule", text: "Eine ganze Klasse lernt an diesem Rechner. Für Lehrkräfte." }
    ]
    function stand(k) { return k.fertig < k.kapitel ? k.fertig + " von " + k.kapitel + " Kapiteln geschafft. Mach weiter, wo du aufgehört hast." : "Alles geschafft! Du kannst jedes Kapitel wiederholen."; }
    Rollfeld {
        id: rolle
        anchors { top: parent.top; left: parent.left; right: parent.right; bottom: fuss.top; bottomMargin: 12 }
        Column {
            width: rolle.width - 12
            spacing: 12
            Satz { width: parent.width; px: 28; font.weight: Font.Bold; text: (start.du ? "Hallo " + start.du + "!" : "Hallo!") + " Womit magst du anfangen?" }
            Flaeche {
                visible: !Anfang.angefangen && Anfang.gelesen.length === 0
                width: parent.width
                height: Math.max(maus.height, wie.implicitHeight) + 24
                Mausbild { id: maus; x: 24; anchors.verticalCenter: parent.verticalCenter; width: 42; height: 64; teil: "links" }
                Satz {
                    id: wie
                    x: 100; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - x - 20
                    text: "So wählst du aus: Schieb die Maus über den Tisch, bis der kleine Pfeil auf einem Feld steht. Drück dann einmal kurz die linke Maustaste."
                }
            }
            // Die zwei Fragen, die fast jeden betreffen, stehen groß oben; alles Übrige kleiner darunter.
            Reihen { id: gross; ab: 0; bis: 2; spalten: Math.min(2, breit) }
            Reihen { ab: 2; bis: start.wege.length; spalten: breit }
        }
    }
    component Reihen: GridLayout {
        id: gitter
        property int ab: 0
        property int bis: 0
        property int spalten: 1
        readonly property int breit: width < 720 * (Anfang.gross ? 1.25 : 1) ? 1 : width < 940 || Anfang.gross ? 2 : 3
        readonly property alias felder: felder
        width: parent.width
        columns: spalten
        rowSpacing: 12
        columnSpacing: 12
        Repeater {
            id: felder
            model: gitter.bis - gitter.ab
            Wahlfeld {
                required property int index
                readonly property int nr: gitter.ab + index
                readonly property var w: start.wege[nr]
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 1
                px: nr < 2 ? 20 : 17
                dran: nr === 0
                bild: w.bild; name: w.name; text: w.text
                onNimm: start.wahl(w.ansicht)
            }
        }
    }
    RowLayout {
        id: fuss
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        spacing: 12
        Umschalter {
            Layout.fillWidth: true
            id: schalter
            text: "Dieses Fenster nach dem Anmelden zeigen"
            contentItem: Satz { text: schalter.text; px: 17; leftPadding: 54; verticalAlignment: Text.AlignVCenter }
            checked: Anfang.beimStart
            onToggled: Anfang.beimStart = checked
        }
        Taster { bild: "auge"; px: 16; padding: 8; text: "Leichter bedienen"; onClicked: K.tue("einstellungen-hilfe") }
    }
}
