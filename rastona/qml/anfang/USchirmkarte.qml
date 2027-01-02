import QtQuick
import ".."

// Der Bildschirm im Kleinen, mit einem Punkt an jedem Teil. Die Leiste liegt dort, wo sie wirklich liegt.
Uebung {
    id: feld
    property var dinge: []
    property var gesehen: []
    property string wahl: ""
    readonly property var ding: dinge.find(d => d.id === wahl) || null
    fertig: dinge.length > 0 && gesehen.length === dinge.length
    readonly property string seite: K.lage.seite
    readonly property bool steht: seite === "links" || seite === "rechts"
    // Wo der Punkt sitzt, gemessen in Anteilen des kleinen Bildschirms. Der Startknopf einer senkrechten Leiste ist unten.
    readonly property real quer: seite === "unten" || seite === "rechts" ? .94 : .06
    readonly property var orte: ({ schreibtisch: [.14, .3], fenster: [.56, .42], leiste: steht ? [quer, .5] : [.5, quer], startknopf: steht ? [quer, .93] : [.05, quer], uhr: steht ? [quer, .08] : [.94, quer] })
    readonly property real bb: Math.min(width * .56, height * 1.6)
    Rectangle {
        id: schirm
        width: feld.bb; height: width / 1.6
        anchors.verticalCenter: parent.verticalCenter
        radius: 8
        clip: true
        border.width: 5
        border.color: "#22292f"
        color: "#5d9cc4"
        Rectangle { x: 5; y: parent.height * .55; width: parent.width - 10; height: parent.height * .45 - 5; color: "#4a8a72" }
        Rectangle {     // ein Fenster
            x: parent.width * .3; y: parent.height * .17
            width: parent.width * .52; height: parent.height * .55
            color: "#f5f7f9"
            border.width: feld.wahl === "fenster" ? 4 : 1
            border.color: feld.wahl === "fenster" ? "#ff8a4c" : "#7d8b96"
            Rectangle { x: 1; y: 1; width: parent.width - 2; height: 20; color: "#ccd5dc"; Bild { anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter } width: 14; height: 14; zeichen: "zu"; farbe: "#22303a" } }
            Repeater { model: 3; Rectangle { required property int index; x: 14; y: 36 + index * 18; width: parent.width * (.75 - index * .13); height: 6; radius: 3; color: "#c3ccd3" } }
        }
        Rectangle {     // die Leiste
            id: leiste
            readonly property int d: Math.round(schirm.height * .12)
            x: feld.seite === "rechts" ? parent.width - d - 5 : 5
            y: feld.seite === "unten" ? parent.height - d - 5 : 5
            width: feld.steht ? d : parent.width - 10
            height: feld.steht ? parent.height - 10 : d
            color: "#1b2730"
            border.width: feld.wahl === "leiste" ? 4 : 0
            border.color: "#ff8a4c"
            Rectangle { y: feld.steht ? parent.height - height : 0; width: leiste.d * (feld.steht ? 1 : 1.3); height: leiste.d; color: feld.wahl === "startknopf" ? "#ff8a4c" : "#2aa198"; Bild { anchors.centerIn: parent; width: 18; height: 18; zeichen: "gitter"; farbe: "#ffffff" } }
            Schrift { x: feld.steht ? (parent.width - width) / 2 : parent.width - width - 10; y: feld.steht ? 8 : (parent.height - height) / 2; text: "10:30"; color: feld.wahl === "uhr" ? "#ff8a4c" : "#ffffff"; font.pixelSize: 13; font.weight: Font.Bold }
        }
        Repeater {
            model: feld.dinge
            Rectangle {
                id: punkt
                required property var modelData
                required property int index
                readonly property bool war: feld.gesehen.includes(modelData.id)
                x: schirm.width * feld.orte[modelData.id][0] - width / 2 + (modelData.id === "startknopf" && !feld.steht ? 34 : 0) - (modelData.id === "uhr" && !feld.steht ? 40 : 0)
                y: schirm.height * feld.orte[modelData.id][1] - height / 2
                width: 34; height: 34; radius: 17
                color: war ? "#4aa96c" : "#ff8a4c"
                border.width: maus.containsMouse || feld.wahl === modelData.id ? 4 : 2
                border.color: "#ffffff"
                Schrift { anchors.centerIn: parent; text: punkt.index + 1; color: "#ffffff"; font.pixelSize: 16; font.weight: Font.Bold }
                MouseArea { id: maus; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; Accessible.role: Accessible.Button; Accessible.name: punkt.modelData.name
                            onClicked: { feld.wahl = punkt.modelData.id; if (!punkt.war) feld.gesehen = feld.gesehen.concat([punkt.modelData.id]); } }
            }
        }
    }
    Flaeche {
        x: schirm.width + 18
        width: parent.width - x
        height: schirm.height
        anchors.verticalCenter: parent.verticalCenter
        Rollfeld {
            id: rolle
            anchors { fill: parent; margins: 16 }
            Column {
                width: rolle.width - 10
                spacing: 10
                Satz { width: parent.width; px: 25; font.weight: Font.Bold; text: feld.ding ? feld.ding.name : "Was ist was?" }
                Satz { width: parent.width; px: 18; text: feld.ding ? Anfang.satz(feld.ding.ist) : "Fang mit der 1 an." }
                Satz { visible: feld.ding !== null; width: parent.width; px: 18; color: Thema.akzent; text: feld.ding ? Anfang.satz(feld.ding.tut) : "" }
                Satz { visible: !!(feld.ding && feld.ding.auch); width: parent.width; px: 15; color: Thema.neben; text: "Andere sagen auch: " + (feld.ding && feld.ding.auch || "") }
            }
        }
    }
}
