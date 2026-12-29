Kachelwahl {
    titel: "Fertig für heute?"
    kacheln: [
        { name: "Sperren", bild: "schloss", tun: () => K.strom("sperren") },
        { name: "Schlafen", bild: "schlaf", tun: () => K.strom("schlaf") },
        { name: "Abmelden", bild: "abmelden", tun: () => K.strom("abmelden") },
        { name: "Neu starten", bild: "neustart", tun: () => K.strom("neustart") },
        { name: "Ausschalten", bild: "aus", tun: () => K.strom("aus") }
    ]
}
