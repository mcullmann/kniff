import QtQuick
import ".."

// Die Tastatur im Kleinen. „an“ nennt die Tasten, die leuchten, mit dem, was darauf steht.
Flaeche {
    id: brett
    property var an: []
    property bool bunt: false           // jede Taste in der Farbe ihres Fingers
    // Kleiner, Ring-, Mittel-, Zeigefinger links, Zeige-, Mittel-, Ring-, kleiner Finger rechts, Daumen
    readonly property var farben: ["#ef6f6c", "#f2a65a", "#f2d15a", "#7fc97f", "#5fc4c0", "#6fa3ef", "#a98bea", "#e58bc4", "#b9bec9"]
    // Welcher Finger drückt diese Taste? Es zählt der Platz in der Reihe, daher stimmt es auch auf Tastaturen anderer Länder.
    function fingerVon(zeichen) {
        for (let r = 0; r < 4; r++) {
            const z = brett.reihen[r].filter(k => !k[1]).map(k => k[0]), i = z.indexOf(zeichen) - (r === 3 && z[0] === "<" ? 1 : 0);
            if (z.includes(zeichen)) return i <= 0 ? 0 : i >= 9 ? 7 : [0, 1, 2, 3, 3, 4, 4, 5, 6][i];
        }
        return 8;
    }
    // Was auf der Taste für diesen Buchstaben steht. Türkische Tastaturen haben zwei: „I“ für ı und „İ“ für i.
    function aufschrift(zeichen) { return zeichen === "i" && brett.reihen[2].some(k => k[0] === "İ") ? "İ" : zeichen.toUpperCase(); }
    property real einheit: Math.min((width - 24) / 15.2, 34)
    // Je Taste: Aufschrift, Breite, Kennung. Die Kennung zählt nur, wo die Aufschrift ein Zeichen ist.
    // Die Zeichen jeder Reihe sind ein Text, damit eine Übersetzung die Tastatur ihres Landes zeigen kann. Die Ränder gleichen aus, wie viele es sind.
    function reihe(davor, zeichen, danach, soll) {
        const z = zeichen.split(" ").map(t => [t]), rest = Math.max(0, soll - z.length);
        return davor.concat(z, danach.length ? [[danach[0], danach[1] + rest].concat(danach.slice(2))] : []);
    }
    readonly property var reihen: [
        reihe([["Esc", 1.2]], "1 2 3 4 5 6 7 8 9 0 ß ´", ["←", 1.9, "Rück"], 12),
        reihe([["⇥", 1.6]], "Q W E R T Z U I O P Ü +", ["↵", 1.5, "Eingabe"], 12),
        reihe([["⇩", 1.8]], "A S D F G H J K L Ö Ä #", ["↵", 1.3, "Eingabe"], 12),
        reihe([["⇧", 1.4, "Umschalt"]], "< Y X C V B N M , . -", ["⇧", 2.7, "Umschalt"], 11),
        [["Strg", 1.5], ["Win", 1.3], ["Alt", 1.3], ["", 6.4, "Leertaste"], ["Alt Gr", 1.5, "AltGr"], ["", 1.1], ["Strg", 2]]]
    implicitHeight: 5 * einheit + 24
    Column {
        anchors.centerIn: parent
        spacing: 4
        Repeater {
            model: brett.reihen
            Row {
                id: reihe
                required property var modelData
                spacing: 4
                Repeater {
                    model: reihe.modelData
                    Rectangle {
                        id: taste
                        required property var modelData
                        readonly property bool hell: brett.an.includes(modelData[2] || modelData[0]) && modelData[0] + (modelData[2] || "") !== ""
                        width: (modelData[1] || 1) * brett.einheit - 3 + ((modelData[1] || 1) - 1) * 1
                        height: brett.einheit - 3
                        radius: 4
                        readonly property color finger: !brett.bunt ? "#ff8a4c" : modelData[2] === "Leertaste" ? brett.farben[8] : brett.farben[brett.fingerVon(modelData[0])]
                        readonly property bool gefaerbt: brett.bunt && (!modelData[1] || modelData[2] === "Leertaste")
                        color: hell ? finger : gefaerbt ? Qt.alpha(finger, .3) : Qt.alpha(Thema.text, .10)
                        border.width: hell && brett.bunt ? 3 : 1
                        border.color: hell && brett.bunt ? Thema.text : hell ? "#ffc9a8" : Qt.alpha(Thema.text, .22)
                        Schrift { anchors.centerIn: parent; text: taste.modelData[0]; color: taste.hell ? "#221004" : Thema.text; font.pixelSize: Math.round(brett.einheit * (text.length > 2 ? .32 : .42)); font.weight: taste.hell ? Font.Bold : Font.Normal }
                    }
                }
            }
        }
    }
}
