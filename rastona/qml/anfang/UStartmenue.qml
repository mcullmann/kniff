import QtQuick
import ".."

Uebung {
    id: feld
    property int stand: 0
    readonly property bool offen: K.modus === "start"
    onOffenChanged: if (offen) stand = Math.max(stand, 1); else if (stand === 1) stand = 2
    fertig: stand === 2
    Schrittliste { width: parent.width; stand: feld.stand; schritte: ["Klick auf den Startknopf in der Ecke. Das Startmenü geht auf.", "Klick noch einmal darauf. Das Startmenü geht wieder zu."] }
}
