import QtQuick
import ".."

// Kapitel zu Ende: Sterne, neue Abzeichen und was als Nächstes kommt. Fehlt ein Stern, steht da, wofür es ihn gibt.
Item {
    id: feld
    property var kapitel: ({ id: "", name: "", seiten: [] })
    property int sterne: 0
    property var abzeichen: []
    readonly property real platz: height - knoepfe.height - 12
    property bool alles: false
    property bool urkunde: false
    property string danach: ""
    signal pause()
    signal weiter()
    signal karte()
    signal nochmal(int seite)
    signal zurUrkunde()
    readonly property bool spiel: Anfang.spiel
    readonly property var offene: kapitel.seiten.filter(s => s.kennung && !Anfang.geloeste.includes(s.kennung))
    readonly property int quiz: kapitel.seiten.findIndex(s => s.quiz)
    readonly property bool quizOffen: quiz >= 0 && !Anfang.quizze.includes(kapitel.id)
    onVisibleChanged: if (visible) (danach && !urkunde ? nach : fertig).forceActiveFocus()
    Rollfeld {
        id: rolle
        anchors { top: parent.top; left: parent.left; right: parent.right; bottom: knoepfe.top; bottomMargin: 12 }
        Item {
            width: rolle.width - 12
            implicitHeight: Math.max(feld.platz, inhalt.height)
            Column {
                id: inhalt
                anchors.horizontalCenter: parent.horizontalCenter
                y: Math.max(0, (feld.platz - height) / 2)
                width: Math.min(parent.width, 680)
                spacing: 12
                Grid {      // auf niedrigen Bildschirmen nebeneinander, damit die Abzeichen noch zu sehen sind
                    anchors.horizontalCenter: parent.horizontalCenter
                    readonly property bool flach: feld.height < 620
                    columns: flach ? 2 : 1
                    horizontalItemAlignment: Grid.AlignHCenter
                    verticalItemAlignment: Grid.AlignVCenter
                    spacing: flach ? 24 : 16
                    Funki { width: parent.flach ? 84 : 116 }
                    Sterne { visible: feld.spiel; zahl: feld.sterne; px: parent.flach ? 46 : 58; huepfen: feld.visible }
                }
                Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 28; font.weight: Font.Bold; text: feld.alles ? "Du hast den ganzen Kurs geschafft!" : "Kapitel „" + feld.kapitel.name + "“ geschafft!" }
                Satz {
                    width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 18; color: Thema.neben
                    text: !feld.spiel || feld.sterne === 3 ? (feld.alles ? "Nachschlagen und wiederholen kannst du hier jederzeit." : "Mach weiter oder gönn dir eine Pause. Rastona merkt sich, wo du bist.")
                        : feld.offene.length ? "Löse jede Übung, die du ausgelassen hast. Dann bekommst du noch einen Stern." : "Den dritten Stern gibt es für das Quiz ohne Fehler. Versuch es, so oft du magst."
                }
                Satz { visible: marken.count > 0; width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 17; font.weight: Font.Bold; color: Thema.akzent; text: marken.count > 1 ? "Neue Abzeichen!" : "Neues Abzeichen!" }
                Grid {
                    visible: marken.count > 0
                    anchors.horizontalCenter: parent.horizontalCenter
                    columns: marken.count > 1 && inhalt.width >= 600 ? 2 : 1
                    spacing: 10
                    Repeater {
                        id: marken
                        model: feld.spiel ? feld.abzeichen : []
                        Abzeichen { required property var modelData; width: Math.min(inhalt.width, marken.count > 1 && inhalt.width >= 600 ? (inhalt.width - 10) / 2 : 420); height: Anfang.gross ? 112 : 92; a: modelData; da: true }
                    }
                }
            }
        }
    }
    // Die Knöpfe bleiben unten stehen, auch wenn es viele Abzeichen gibt.
    Column {
        id: knoepfe
        anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter }
        spacing: 12
        Grid {
            anchors.horizontalCenter: parent.horizontalCenter
            columns: Anfang.gross || feld.width < 760 ? 2 : 3
            horizontalItemAlignment: Grid.AlignHCenter
            spacing: 12
            Taster { id: fertig; betont: !nach.visible; bild: "gitter"; text: "Zur Übersicht"; onClicked: feld.karte() }
            Taster { visible: feld.spiel && feld.offene.length > 0; bild: "stern"; text: "Übung nachholen"; onClicked: feld.nochmal(feld.kapitel.seiten.indexOf(feld.offene[0])) }
            Taster { visible: feld.spiel && feld.offene.length === 0 && feld.quizOffen; bild: "stern"; text: "Quiz wiederholen"; onClicked: feld.nochmal(feld.quiz) }
            Taster { visible: feld.urkunde; betont: true; bild: "fahne"; text: "Urkunde ansehen"; onClicked: feld.zurUrkunde() }
            Taster { id: nach; visible: feld.danach !== ""; betont: true; bild: "vor"; text: "Weiter: " + feld.danach; onClicked: feld.weiter() }
        }
        Taster { anchors.horizontalCenter: parent.horizontalCenter; px: 16; padding: 9; text: "Für heute aufhören"; onClicked: feld.pause() }
    }
    Konfetti { anchors.fill: parent; an: feld.spiel && (feld.sterne === 3 || feld.abzeichen.length > 0 || feld.alles) }
}
