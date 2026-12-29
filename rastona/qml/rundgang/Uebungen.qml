import QtQuick
import QtQuick.Layouts
import ".."
import "../Tipps.js" as Tipps

// Die ersten Tasten zum Ausprobieren. Geübt wird am Fenster des Rundgangs selbst, es springt also wirklich zur Seite.
Rollfeld {
    id: feld
    property var geschafft: []
    // Nur was wirklich belegt ist; bei eigener Belegung stehen hier die eigenen Tasten.
    readonly property var alle: {
        const plan = Tipps.belegt(Werk.tasten), t = id => (plan.find(z => z.id === id) || {}).tasten || [];
        return [
            { id: "links", tasten: t("links"), text: "Das Fenster springt nach links.", danach: "Dort bleibt es, bis du es woanders hinlegst." },
            { id: "rechts", tasten: t("rechts"), text: "Und jetzt nach rechts.", danach: "So passen zwei Fenster nebeneinander." },
            { id: "start", tasten: ["Win"], text: "Kurz antippen öffnet das Startmenü. Noch einmal antippen schließt es.", danach: "Tippe dort einfach los, um etwas zu finden." },
            { id: "hilfe", tasten: ["Win"], text: "Gedrückt halten zeigt dir alle Tasten.", danach: "Du musst dir also nichts merken." }
        ].filter(z => z.tasten.length > 0 && (z.id !== "hilfe" || K.skin.werte.tastenhilfe));
    }
    readonly property var dran: alle.find(z => geschafft.indexOf(z.id) < 0) || null
    function erledigt(id) {
        if (geschafft.indexOf(id) < 0 && alle.some(z => z.id === id)) geschafft = geschafft.concat([id]);
    }
    Connections { target: Gang; function onGedrueckt(aktion) { feld.erledigt(aktion); } }
    Connections {
        target: K
        function onOffenGeaendert() { if (K.modus === "start") feld.erledigt("start"); }
        function onWinGeaendert() { if (K.winGehalten) feld.erledigt("hilfe"); }
    }
    Column {
        width: feld.width - 10
        spacing: 10
        Repeater {
            model: feld.alle
            Rectangle {
                id: zeile
                required property var modelData
                readonly property bool fertig: feld.geschafft.indexOf(modelData.id) >= 0
                readonly property bool jetzt: feld.dran !== null && feld.dran.id === modelData.id
                width: parent.width
                height: Math.max(66, worte.implicitHeight + 24)
                radius: Math.max(8, Thema.ecke)
                color: fertig ? Qt.alpha(Thema.akzent, .20) : Qt.alpha(Thema.text, jetzt ? .09 : .04)
                border.width: jetzt ? 2 : 0
                border.color: Thema.akzent
                Accessible.role: Accessible.StaticText
                Accessible.name: modelData.tasten.join(" und ") + ": " + worte.text + (fertig ? " Geschafft." : "")
                RowLayout {
                    anchors { fill: parent; leftMargin: 16; rightMargin: 16 }
                    spacing: 16
                    Row {
                        Layout.preferredWidth: 104
                        spacing: 6
                        Repeater { model: zeile.modelData.tasten; Taste { required property string modelData; text: modelData; schrift: Thema.text; groesse: 17 } }
                    }
                    Schrift {
                        id: worte
                        Layout.fillWidth: true
                        text: zeile.fertig ? zeile.modelData.danach : zeile.modelData.text
                        font.pixelSize: 16
                        wrapMode: Text.WordWrap
                    }
                    Bild { Layout.preferredWidth: 26; Layout.preferredHeight: 26; opacity: zeile.fertig ? 1 : .3; zeichen: zeile.fertig ? "sternvoll" : "stern"; farbe: zeile.fertig ? Thema.akzent : Thema.text }
                }
            }
        }
        Schrift {
            width: parent.width
            topPadding: 4
            text: feld.dran === null ? "Alles geschafft. Stark!" : "Klappt eine Taste nicht? Dann geh einfach weiter."
            color: feld.dran === null ? Thema.text : Thema.neben
            font.weight: feld.dran === null ? Font.DemiBold : Font.Normal
            wrapMode: Text.WordWrap
        }
    }
}
