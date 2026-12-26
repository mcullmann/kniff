import QtQuick

// Zählt ganze Rasten des Mausrads. Touchpads und feine Räder melden viele kleine Teile davon.
QtObject {
    property real rest: 0
    // Zahl der Rasten; positiv heißt nach hinten gedreht, also weiter
    function rasten(e) {
        const d = e.angleDelta.y || e.angleDelta.x;
        if (d * rest < 0) rest = 0;     // Richtung gewechselt
        rest += d;
        const n = Math.trunc(rest / 120);
        rest -= n * 120;
        return K.skin.werte.radumkehr ? n : -n;
    }
}
