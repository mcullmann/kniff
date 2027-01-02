import QtQuick
import ".."

// Die Urkunde, wie sie gedruckt aussieht (urkunde.py).
Item {
    id: feld
    property string kurs: ""
    property string kennung: ""         // ein Schüler aus der Liste der Lehrkraft, leer: ich selbst
    onVisibleChanged: if (visible) Schule.zeigeUrkunde(kurs, kennung)
    Image {
        id: bild
        anchors { top: parent.top; left: parent.left; right: parent.right; bottom: reihe.top; bottomMargin: 12 }
        fillMode: Image.PreserveAspectFit
        source: Schule.urkundenbild
        smooth: true
        mipmap: true
        Accessible.role: Accessible.Graphic
        Accessible.name: "Bild der Urkunde"
    }
    Column {
        id: reihe
        anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter }
        spacing: 6
        Taster { anchors.horizontalCenter: parent.horizontalCenter; betont: true; bild: "drucker"; text: "Speichern und drucken"; onClicked: Schule.druckeUrkunde(feld.kurs, feld.kennung) }
        Satz { anchors.horizontalCenter: parent.horizontalCenter; px: 15; color: Thema.neben; text: "Die Urkunde liegt danach in „Dokumente“ und öffnet sich zum Drucken." }
    }
}
