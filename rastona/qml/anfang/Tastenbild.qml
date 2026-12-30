import QtQuick
import ".."

// Die Tastatur im Kleinen. „an“ nennt die Tasten, die leuchten, mit dem, was darauf steht.
Flaeche {
    id: brett
    property var an: []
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
        spacing: 3
        Repeater {
            model: brett.reihen
            Row {
                id: reihe
                required property var modelData
                spacing: 3
                Repeater {
                    model: reihe.modelData
                    Rectangle {
                        id: taste
                        required property var modelData
                        readonly property bool hell: brett.an.includes(modelData[2] || modelData[0]) && modelData[0] + (modelData[2] || "") !== ""
                        width: (modelData[1] || 1) * brett.einheit - 3 + ((modelData[1] || 1) - 1) * 1
                        height: brett.einheit - 3
                        radius: 4
                        color: hell ? "#ff8a4c" : Qt.alpha(Thema.text, .10)
                        border.width: 1
                        border.color: hell ? "#ffc9a8" : Qt.alpha(Thema.text, .22)
                        Schrift { anchors.centerIn: parent; text: taste.modelData[0]; color: taste.hell ? "#221004" : Thema.text; font.pixelSize: Math.round(brett.einheit * (text.length > 2 ? .32 : .42)); font.weight: taste.hell ? Font.Bold : Font.Normal }
                    }
                }
            }
        }
    }
}
