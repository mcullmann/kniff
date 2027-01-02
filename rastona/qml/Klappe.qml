import QtQuick

// Das Fenster über der Leiste. Es zeigt immer genau einen Bereich.
Klappfenster {
    id: klappe
    readonly property bool gemeint: K.modus !== "" && K.modus !== "start"
    readonly property var item: lader.item
    auf: gemeint && item !== null
    breite: item ? item.breite : 400
    hoehe: item ? item.hoehe : 300
    platz: ["schnell", "zeit", "ki"].includes(K.modus) ? "ende" : "mitte"
    ort: K.modus === "ablage" ? K.ablageort : null
    rollt: ["zeit", "skins", "ablage", "tricks"].includes(K.modus)
    weich: K.modus === "zeit" && Widgets.formbar
    // Ein Menü über der Klappe lässt sie offen. Danach ist sie wieder vorn, es sei denn, jemand hat daneben geklickt.
    property var menue: null
    haelt: menue !== null && menue.visible && menue.bleibt
    onHaeltChanged: if (!haelt && auf) danach.restart()
    Timer { id: danach; interval: 120; onTriggered: if (klappe.auf && !klappe.active && !klappe.haelt) { if (klappe.menue.erledigt) K.holeVor("klappe"); else klappe.weg(); } }
    onWeg: if (gemeint) K.klappe_zu()

    flaeche.beschnitten: weich
    Loader {
        id: lader
        width: klappe.innen.width / klappe.mass      // „innen“ ist schon vergrößert, die Bühne darunter vergrößert noch einmal
        height: klappe.innen.height / klappe.mass
        focus: true
        active: klappe.gemeint
        sourceComponent: ({ ablage: ablage, karte: karte, befehle: befehle, tricks: tricks, schnell: schnell, zeit: zeit,
                            bildschirme: bildschirme, ausschalten: ausschalten,
                            schublade: schublade, diktat: diktat, zeichen: zeichen, film: film, ki: ki, setups: setups, neues: neues, sprache: sprache })[K.modus] || skins
        onLoaded: item.forceActiveFocus()
        Keys.onEscapePressed: K.klappe_zu()
    }
    onActiveChanged: if (active && item) item.forceActiveFocus()

    Component {
        id: skins
        SkinWahl {
            aktuell: K.skin.id
            geaendert: K.skin.geaendert
            onGewaehlt: kennung => {
                K.skinSetzen(kennung);      // zuerst: Die Auswahl steht noch im Standbild und vergeht mit dem bisherigen Skin
                K.klappe_zu();
            }
            onAnpassen: (option, wert) => K.anpassen(option, wert)
            onZuruecksetzen: option => K.zuruecksetzen(option)
        }
    }
    Component { id: ablage; AblageListe {} }
    Component { id: karte; Tastaturkarte {} }
    Component { id: befehle; Befehlsfeld {} }
    Component { id: tricks; Tricks {} }
    Component { id: schnell; Schnell {} }
    Component { id: zeit; Zeit {} }
    Component { id: bildschirme; Bildschirme {} }
    Component { id: ausschalten; Ausschalten {} }
    Component { id: schublade; Schublade {} }
    Component { id: diktat; Diktat {} }
    Component { id: sprache; Sprachklappe {} }
    Component { id: zeichen; Zeichenwahl {} }
    Component { id: film; Filmwahl {} }
    Component { id: ki; KiFeld {} }
    Component { id: setups; Setupwahl {} }
    Component { id: neues; NeuesListe {} }
}
