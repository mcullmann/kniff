import QtQuick
import QtQuick.Layouts

// Bildschirm aufnehmen (Win+Umschalt+R): was, und was dazu
FocusScope {
    id: feld
    readonly property var s: Film.stand
    readonly property int breite: Math.max(kacheln.breite, 720)
    readonly property int hoehe: kacheln.hoehe + dazu.implicitHeight + 20
    Kachelwahl {
        id: kacheln
        focus: true
        width: parent.width
        height: hoehe
        titel: "Was möchtest du aufnehmen?"
        kacheln: (feld.s.schirme > 1 ? Array.from({ length: Math.min(feld.s.schirme, 3) }, (_, i) => ({ name: "Bildschirm " + (i + 1), bild: "monitor", tun: () => Film.los("schirm-" + (i + 1)) }))
                                     : [{ name: "Ganzer Bildschirm", bild: "monitor", tun: () => Film.los("schirm") }])
            .concat([{ name: "Fenster", bild: "fenster", tun: () => Film.los("fenster") }, { name: "Bereich", bild: "schere", tun: () => Film.los("bereich") }])
    }
    ColumnLayout {
        id: dazu
        anchors { left: parent.left; right: parent.right; top: kacheln.bottom; leftMargin: 16; rightMargin: 16 }
        spacing: 10
        Flow {
            Layout.fillWidth: true
            spacing: 24
            component Dazu: Umschalter {
                required property string schluessel
                required property bool da
                enabled: da
                opacity: da ? 1 : .5
                checked: da && R.werte[schluessel]
                onToggled: R.setze(schluessel, checked)
            }
            Dazu { text: da ? "Ton vom Rechner" : "Kein Ton gefunden"; schluessel: "film.ton"; da: feld.s.ton }
            Dazu { text: da ? "Mikrofon" : "Kein Mikrofon gefunden"; schluessel: "film.mikrofon"; da: feld.s.mikrofon }
            Dazu { text: da ? "Kamerabild" : "Keine Kamera gefunden"; schluessel: "film.kamera"; da: feld.s.kamera !== "" }
        }
        Schrift {
            readonly property var tasten: Werk.tasten["film"] || []
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            color: Thema.neben
            text: "Beenden: auf die rote Zeit in der Leiste klicken" + (tasten.length ? " oder " + tasten.join(" + ") + " drücken." : ".")
        }
    }
}
