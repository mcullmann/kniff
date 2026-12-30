import QtQuick
import ".."

Uebung {
    id: feld
    property bool daneben: false
    hinweis: fertig ? "" : daneben ? "Halte die Taste gedrückt, bis der Stern im Kasten ist." : ""
    Flaeche { anchors.fill: parent }
    Mausbild { x: 34; anchors.verticalCenter: parent.verticalCenter; teil: "links" }
    Rectangle {
        id: kasten
        x: feld.width - width - 50
        anchors.verticalCenter: parent.verticalCenter
        width: 190; height: 170; radius: 12
        color: Qt.alpha(Thema.akzent, feld.fertig ? .3 : stern.getragen ? .2 : .06)
        border.width: 3
        border.color: Qt.alpha(Thema.akzent, .8)
        Satz { visible: !feld.fertig; anchors.centerIn: parent; text: "Hierhin"; px: 20 }
    }
    Ziehding {
        id: stern
        name: "Stern"
        bild: "sternvoll"
        farbe: "#f2b134"
        zuhause: feld.fertig ? Qt.point(kasten.x + (kasten.width - width) / 2, kasten.y + (kasten.height - height) / 2) : Qt.point(200, (feld.height - height) / 2)
        onAngeklickt: feld.daneben = true
        onLosgelassen: (mx, my) => {
            if (mx > kasten.x && mx < kasten.x + kasten.width && my > kasten.y && my < kasten.y + kasten.height) feld.fertig = true;
            else feld.daneben = true;
            heim();
        }
    }
}
