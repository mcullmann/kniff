import QtQuick
import ".."

// Zeilen, die vom Rechner abhängen (auskunft.py). Ohne Zeilen steht dort, warum.
Karte {
    id: karte
    required property string liste
    property string leer: ""
    property bool alles: false          // auch Zeilen mit dem Merkmal „fein“ und technische Angaben zeigen
    property bool geladen: Auskunft.istGeladen(liste)
    readonly property var modell: Auskunft.liste(liste)
    readonly property bool zeigen: modell.count > 0 || leer !== "" || !geladen
    Connections { target: Auskunft; function onFertig(name) { if (name === karte.liste) karte.geladen = true; } }
    Repeater {
        model: karte.modell
        Stellzeile {
            required property var model
            required property int index
            width: karte.width
            visible: karte.alles || !model.z.fein
            z_: karte.alles && model.z.technik ? Object.assign({}, model.z, { hilfe: [model.z.hilfe, model.z.technik].filter(t => t).join(" · ") }) : model.z
            wert: model.z.wert
            strich: index > 0
            onGeaendert: neu => Auskunft.tue(karte.liste, model.id, neu)
            onKnopf: k => Auskunft.tue(karte.liste, model.id + "/" + k, true)
        }
    }
    Schrift {
        visible: karte.modell.count === 0
        width: karte.width
        padding: 16
        wrapMode: Text.WordWrap
        text: karte.geladen ? karte.leer : "Einen Moment …"
        color: Thema.neben
    }
}
