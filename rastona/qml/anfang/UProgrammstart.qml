import QtQuick
import ".."

Uebung {
    id: feld
    property int stand: 0
    readonly property bool offen: Anfang.dateienOffen
    function schau() { if (stand === 0 && K.modus === "start") stand = 1; if (stand < 2 && offen) stand = 2; else if (stand === 2 && !offen) stand = 3; }
    Component.onCompleted: schau()
    onOffenChanged: schau()
    Connections { target: K; function onOffenGeaendert() { feld.schau(); } }
    fertig: stand === 3
    Schrittliste {
        width: parent.width
        stand: feld.stand
        schritte: ["Klick auf den Startknopf.", "Tippe: dateien. Drück die Eingabetaste.", "Das Programm „Dateien“ ist offen. Schließ es wieder mit dem Kreuz " + Anfang.satz("{ecke}") + "."]
    }
}
