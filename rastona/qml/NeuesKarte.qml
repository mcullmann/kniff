import QtQuick
import QtQuick.Layouts
import QtQuick.Window

// Nach einem Update: kleine Karte mit den Neuerungen, wo auch die Meldungen stehen. Sie nimmt niemandem die Tastatur weg
// und wartet, bis jemand sie wegklickt. Mit Tasten bedienbar ist die Liste (NeuesListe.qml).
Window {
    id: fenster
    required property var lage
    property bool frei: true        // Kein anderes Fenster von Rastona braucht gerade den Platz.
    readonly property var inhalt: Neues.karte === "" ? null : JSON.parse(Neues.karte)
    readonly property string ort: R.werte["meldung.ort"]
    readonly property bool oben: ort.startsWith("oben") || ort === "leiste" && lage.seite === "oben"
    readonly property real mass: Math.max(1, Math.min(Thema.mass, (lage.frei.width - 28) / 400, (lage.frei.height - 28) / (spalte.implicitHeight + 32)))
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    title: "Neu in Rastona"
    width: Math.round(400 * mass) + 48
    height: Math.ceil((spalte.implicitHeight + 32) * mass) + 48
    x: ort.endsWith("links") ? lage.frei.x - 10 : ort === "obenmitte" ? lage.frei.x + (lage.frei.width - width) / 2 : lage.frei.x + lage.frei.width - width + 10
    y: oben ? lage.frei.y - 14 : lage.frei.y + lage.frei.height - height + 14
    visible: inhalt !== null && frei && K.modus === "" && !Spiel.stand.an
    Ansage { an: fenster.visible; text: fenster.inhalt ? "Neu in Rastona: " + fenster.inhalt.punkte.map(p => p.name).join(", ") : "" }
    Kasten {
        anchors.fill: parent
        anchors.margins: 24
        ColumnLayout {
            id: spalte
            x: 16 * fenster.mass; y: 16 * fenster.mass
            width: 368
            scale: fenster.mass
            transformOrigin: Item.TopLeft
            spacing: 14
            RowLayout {
                spacing: 8
                Ueberschrift { Layout.fillWidth: true; text: "Neu in Rastona"; font.pixelSize: 18 }
                Bildknopf { bild: "zu"; groesse: 14; padding: 6; text: "Schließen"; onClicked: Neues.gesehen() }
            }
            Repeater {
                model: fenster.inhalt ? fenster.inhalt.punkte : []
                NeuesPunkt { required property var modelData; Layout.fillWidth: true; neu: modelData }
            }
            RowLayout {
                spacing: 8
                Knopf { text: fenster.inhalt && fenster.inhalt.mehr ? "Alles ansehen (" + fenster.inhalt.mehr + " mehr)" : "Alles ansehen"; onClicked: K.zeige("neues") }
                Item { Layout.fillWidth: true }
                Knopf { text: "Alles klar"; betont: true; onClicked: Neues.gesehen() }
            }
        }
    }
}
