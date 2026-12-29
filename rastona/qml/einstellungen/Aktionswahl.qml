import QtQuick
import QtQuick.Layouts
import ".."

// Was soll passieren? Eine Aktion von Rastona, ein Programm oder ein eigener Befehl.
ColumnLayout {
    id: wahl
    property string name: ""
    property string wert: ""
    property string art: wert.startsWith("befehl:") ? "befehl:" : wert.startsWith("start:") ? "start:" : ""
    onWertChanged: art = wert.startsWith("befehl:") ? "befehl:" : wert.startsWith("start:") ? "start:" : ""
    signal gewaehlt(string neu)
    spacing: 6
    Waehler {
        Layout.fillWidth: true
        name: wahl.name
        werte: [Werk.aktionen[0], ["start:", "Ein Programm öffnen …"], ["befehl:", "Einen Befehl ausführen …"]].concat(Werk.aktionen.slice(1))
        wert: wahl.art || wahl.wert
        onGewaehlt: neu => {
            if (neu === "start:" || neu === "befehl:") {
                wahl.art = neu;
            } else {
                wahl.art = "";
                wahl.gewaehlt(neu);
            }
        }
    }
    Loader {
        Layout.fillWidth: true
        active: wahl.art !== ""
        visible: active
        sourceComponent: wahl.art === "start:" ? programm : befehl
        Component { id: programm; Waehler { name: wahl.name + ": Programm"; werte: Werk.programmwahl; wert: wahl.wert.startsWith("start:") ? wahl.wert.slice(6) : ""; onGewaehlt: neu => { if (neu) wahl.gewaehlt("start:" + neu); } } }
        Component {
            id: befehl
            RowLayout {
                spacing: 6
                Eingabe {
                    id: feld
                    Layout.fillWidth: true
                    font.pixelSize: 14
                    font.family: "monospace"
                    placeholderText: "Befehl wie im Terminal"
                    Accessible.name: wahl.name + ": Befehl"
                    text: wahl.wert.startsWith("befehl:") ? wahl.wert.slice(7) : ""
                    onAccepted: if (text.trim()) wahl.gewaehlt("befehl:" + text.trim())
                }
                Knopf { visible: feld.text.trim() !== "" && "befehl:" + feld.text.trim() !== wahl.wert; bild: "haken"; betont: true; Accessible.name: "Übernehmen"; onClicked: feld.accepted() }
            }
        }
    }
}
