pragma Singleton
import QtQuick

// Farben und Schrift für alles, was aufklappt.
QtObject {
    readonly property var k: K.skin.klappe
    readonly property color grund: k.grund
    readonly property color feld: k.feld
    readonly property color text: k.text
    readonly property color neben: k.neben
    readonly property color akzent: k.akzent
    readonly property color akzenttext: k.akzenttext
    readonly property color rand: k.rand
    readonly property int radius: k.radius
    // Aus einem Guss: Was am Rand anliegt, ist überall eckig; rund ist nur, was frei steht.
    readonly property bool guss: K.skin.werte.knopfform === "durchgehend" && !K.skin.leiste.schwebend
    readonly property int ecke: Math.min(K.skin.symbole.radius, 9)
    readonly property string schriftart: K.schriftart
    // „Schrift und Knöpfe größer“: wächst in Leiste, Startmenü, Klappen, Menüs und Meldungen gemeinsam.
    readonly property real mass: (K.skin.werte.textgroesse || 100) / 100
    readonly property int dauer: R.werte["hilfe.ruhe"] || Spiel.stand.ruhig ? 0 : Math.round(1.6 * K.skin.werte.tempo)
}
