import QtQuick
import "Worte.js" as Worte

// Wetterzeichen aus Sonne oder Mond, Wolke und dem, was herunterkommt
Item {
    id: w
    property int code: 0
    property bool tags: true
    property color farbe: "#ffffff"
    readonly property var art: Worte.wetterart(code)
    readonly property bool halb: art[1] === "halb"
    readonly property bool nass: art[2] !== ""
    readonly property real strich: width > 40 ? 1.3 : 1.7
    Bild {
        visible: w.halb || w.art[1] === "sonne"
        width: w.halb ? w.width * .62 : w.width; height: width
        x: w.halb ? w.width * .4 : 0
        zeichen: w.tags ? "sonne" : "schlaf"
        farbe: w.tags ? "#ffd45e" : "#dfe6ff"
        strich: w.strich
    }
    Bild {
        visible: w.art[1] !== "sonne"
        width: w.halb ? w.width * .86 : w.width; height: width
        y: (w.halb ? w.height * .16 : 0) - (w.nass ? w.height * .14 : 0)
        zeichen: w.art[1] === "nebel" ? "nebel" : "wolke"
        farbe: w.farbe
        strich: w.strich
    }
    Bild {
        visible: w.nass
        width: w.art[2] === "blitz" ? w.width * .5 : w.width * .9; height: width
        x: (w.width - width) / 2
        y: w.art[2] === "blitz" ? w.height * .55 : w.height * .12
        zeichen: w.nass ? w.art[2] : "tropfen"
        farbe: w.art[2] === "blitz" ? "#ffd45e" : w.art[2] === "flocken" ? "#ffffff" : "#a9d6ff"
        strich: w.art[2] === "flocken" ? 2.4 : w.strich
    }
}
