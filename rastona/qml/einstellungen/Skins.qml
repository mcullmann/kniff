import QtQuick
import ".."

// Dieselbe Skin-Auswahl wie unter Win + Y, mit allen Reglern.
Karte {
    rand: 4
    SkinWahl {
        width: parent.width
        height: hoehe
        aktuell: K.skin.id
        geaendert: K.skin.geaendert
        onGewaehlt: kennung => K.skinSetzen(kennung)
        onAnpassen: (option, wert) => K.anpassen(option, wert)
        onZuruecksetzen: option => K.zuruecksetzen(option)
    }
}
