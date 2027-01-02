import QtQuick
import ".."

// Geübt wird an einem echten Fenster (Uebungsfenster.qml). Hier steht nur, wie weit man ist.
Uebung {
    id: feld
    fertig: Anfang.fensterstand >= 6
    readonly property bool weggelegt: Anfang.uebungsfensterDa && Anfang.fensterstand === 4
    onWeggelegtChanged: Anfang.zeige(weggelegt ? "leiste" : "")
    hinweis: weggelegt ? Anfang.fensterhilfe : ""
    Component.onDestruction: { Anfang.zeige(""); Anfang.uebungsfensterZu(); }
    Column {
        width: parent.width
        spacing: 12
        Taster { visible: !Anfang.uebungsfensterDa && !feld.fertig; betont: true; bild: "fenster"; text: Anfang.fensterstand > 0 ? "Fenster noch einmal öffnen" : "Fenster öffnen"; onClicked: Anfang.oeffneUebungsfenster() }
        Schrittliste { width: parent.width; spacing: 6; stand: Anfang.fensterstand; schritte: Anfang.fensterschritte }
    }
}
