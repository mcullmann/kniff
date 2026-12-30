import QtQuick
import ".."

Uebung {
    id: feld
    property var drin: ({})
    property bool falsch: false
    readonly property var dinge: [{ id: "strand", name: "Strand", bild: "bild", ziel: "fotos" }, { id: "brief", name: "Brief an Oma", bild: "blatt", ziel: "briefe" },
                                  { id: "hund", name: "Hund", bild: "bild", ziel: "fotos" }, { id: "rechnung", name: "Rechnung", bild: "blatt", ziel: "briefe" }]
    readonly property var ordner: [{ id: "fotos", name: "Fotos" }, { id: "briefe", name: "Briefe" }]
    fertig: Object.keys(drin).length === dinge.length
    hinweis: falsch && !fertig ? "Schau auf das Bild und den Namen: Gehört das zu den Fotos oder zu den Briefen?" : ""
    Flaeche { anchors.fill: parent }
    Repeater {
        id: ziele
        model: feld.ordner
        Rectangle {
            required property var modelData
            required property int index
            width: Math.min(260, feld.width / 2 - 60); height: Math.min(150, feld.height * .46)
            x: feld.width * (index ? .75 : .25) - width / 2
            y: feld.height - height - 16
            radius: 12
            color: Qt.alpha(Thema.akzent, .1)
            border.width: 2
            border.color: Qt.alpha(Thema.akzent, .7)
            readonly property int zahl: feld.dinge.filter(d => feld.drin[d.id] && d.ziel === modelData.id).length
            Column {
                anchors.centerIn: parent
                Bild { anchors.horizontalCenter: parent.horizontalCenter; width: 58; height: 58; zeichen: "ordner"; farbe: Thema.akzent }
                Satz { anchors.horizontalCenter: parent.horizontalCenter; text: modelData.name; px: 19; font.weight: Font.Bold }
                Satz { anchors.horizontalCenter: parent.horizontalCenter; text: zahl === 0 ? "noch leer" : zahl === 1 ? "1 Datei" : zahl + " Dateien"; px: 15; color: Thema.neben }
            }
        }
    }
    Repeater {
        model: feld.dinge
        Ziehding {
            required property var modelData
            required property int index
            visible: !feld.drin[modelData.id]
            name: modelData.name
            bild: modelData.bild
            zuhause: Qt.point(feld.width * (index + .5) / 4 - width / 2, 14)
            onLosgelassen: (mx, my) => {
                for (let i = 0; i < ziele.count; i++) {
                    const z = ziele.itemAt(i);
                    if (mx < z.x || mx > z.x + z.width || my < z.y || my > z.y + z.height) continue;
                    if (z.modelData.id === modelData.ziel) { feld.falsch = false; feld.drin = Object.assign({}, feld.drin, { [modelData.id]: true }); return; }
                    feld.falsch = true;
                }
                heim();
            }
        }
    }
}
