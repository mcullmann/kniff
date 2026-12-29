Kachelwahl {
    titel: "Welche Bildschirme?"
    kacheln: [
        { name: "Nur dieser", bild: "fenster", tun: () => K.bildschirme("innen") },
        { name: "Doppelt", bild: "bild", tun: () => K.bildschirme("gleich") },
        { name: "Erweitern", bild: "plus", tun: () => K.bildschirme("weiter") },
        { name: "Nur der andere", bild: "monitor", tun: () => K.bildschirme("aussen") },
        { name: "Mehr …", bild: "regler", tun: () => K.tue("einstellungen-bildschirm") }
    ]
}
