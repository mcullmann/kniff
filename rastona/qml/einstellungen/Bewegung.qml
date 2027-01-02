import QtQuick
import ".."

// Was sich auf dem Schreibtisch bewegt. Die Wirkung ist sofort dahinter zu sehen.
Karte {
    id: karte
    titel: "Was soll sich bewegen?"
    readonly property string jetzt: R.werte["grund.bewegt"]
    Column {
        width: parent.width
        padding: 12
        topPadding: 6
        spacing: 12
        Flow {
            width: parent.width - 28
            spacing: 8
            Repeater {
                model: [["aus", "Nichts", "zu"], ["bild", "Das Bild selbst", "bild"], ["wellen", "Lichtwellen", "nebel"], ["polarlicht", "Polarlicht", "wolke"], ["sterne", "Sterne", "stern"],
                    ["funken", "Glühwürmchen", "tipp"], ["blasen", "Seifenblasen", "blase"], ["schnee", "Schnee", "flocke"], ["blaetter", "Blätter", "laub"]]
                Knopf {
                    required property var modelData
                    text: modelData[1]
                    bild: modelData[2]
                    betont: karte.jetzt === modelData[0]
                    Accessible.checked: betont
                    onClicked: R.setze("grund.bewegt", modelData[0])
                }
            }
        }
        Schrift {
            width: parent.width - 28
            wrapMode: Text.WordWrap
            color: Thema.neben
            font.pixelSize: 13
            text: karte.jetzt === "aus" ? "„Das Bild selbst“ lässt zum Beispiel die Wellen im Bild schwingen. Alles andere geht auch über deinen eigenen Fotos."
                : Grund.pause ? "Steht gerade still: " + Grund.pause
                : "Verdecken Fenster den ganzen Schreibtisch, macht die Bewegung Pause. Das spart Strom." + (Grund.hoechstens < 60 ? " Rastona findet hier keine Grafikkarte: Es ruckelt und bremst den Rechner." : "")
        }
    }
}
