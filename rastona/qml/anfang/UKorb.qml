import QtQuick
import ".."

Uebung {
    id: feld
    property string lage: "da"      // da, weg, offen, zurueck
    fertig: lage === "zurueck"
    hinweis: lage === "weg" ? "Das Foto liegt jetzt im Papierkorb. Klick ihn an." : lage === "offen" ? "Klick auf „Zurückholen“." : ""
    Flaeche { anchors.fill: parent }
    Ziehding {
        id: foto
        visible: feld.lage === "da" || feld.lage === "zurueck"
        name: "Strand"
        bild: "bild"
        zuhause: Qt.point(feld.width * .2 - width / 2, (feld.height - height) / 2)
        onLosgelassen: (mx, my) => {
            if (feld.lage === "da" && mx > korb.x && mx < korb.x + korb.width && my > korb.y && my < korb.y + korb.height) feld.lage = "weg";
            heim();
        }
    }
    Rectangle {
        id: korb
        width: 190; height: 170; radius: 12
        x: feld.width * .76 - width / 2
        anchors.verticalCenter: parent.verticalCenter
        color: Qt.alpha(Thema.akzent, foto.getragen || korbmaus.containsMouse ? .25 : .08)
        border.width: 2
        border.color: Qt.alpha(Thema.akzent, .7)
        Column {
            anchors.centerIn: parent
            spacing: 4
            Bild { anchors.horizontalCenter: parent.horizontalCenter; width: 66; height: 66; zeichen: "muell" }
            Satz { anchors.horizontalCenter: parent.horizontalCenter; text: "Papierkorb"; px: 19; font.weight: Font.Bold }
            Satz { anchors.horizontalCenter: parent.horizontalCenter; text: feld.lage === "weg" || feld.lage === "offen" ? "1 Datei" : "leer"; px: 15; color: Thema.neben }
        }
        MouseArea { id: korbmaus; anchors.fill: parent; hoverEnabled: true; Accessible.role: Accessible.Button; Accessible.name: "Papierkorb"; onClicked: if (feld.lage === "weg") feld.lage = "offen" }
    }
    Rectangle {
        visible: feld.lage === "offen"
        anchors.centerIn: parent
        anchors.horizontalCenterOffset: -parent.width * .14
        width: 330; height: 170; radius: 10
        color: Thema.grund
        border.width: 1
        border.color: Qt.alpha(Thema.text, .4)
        Column {
            anchors.centerIn: parent
            spacing: 14
            Row { anchors.horizontalCenter: parent.horizontalCenter; spacing: 12; Bild { width: 40; height: 40; zeichen: "bild" } Satz { anchors.verticalCenter: parent.verticalCenter; text: "Strand"; px: 19 } }
            Taster { betont: true; bild: "widerruf"; text: "Zurückholen"; onClicked: feld.lage = "zurueck" }
        }
    }
}
