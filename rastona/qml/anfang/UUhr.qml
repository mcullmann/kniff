import QtQuick
import ".."

Uebung {
    id: feld
    property int stand: 0
    readonly property bool offen: K.modus === "zeit"
    onOffenChanged: if (offen) stand = Math.max(stand, 1); else if (stand === 1) stand = 2
    fertig: stand === 2
    Schrittliste { width: parent.width; stand: feld.stand; schritte: ["Klick auf die Uhr in der Leiste. Der Kalender geht auf.", "Klick noch einmal auf die Uhr. Der Kalender geht wieder zu."] }
}
