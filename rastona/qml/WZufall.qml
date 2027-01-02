import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: ""
    readonly property string was: ["wuerfel", "muenze", "namen"].includes(karte.o.was) ? karte.o.was : "wuerfel"
    property var augen: []
    property string seite: ""
    property string name: ""
    property int dreht: 0
    readonly property var namen: karte.o.namen.split(/[,\n]/).map(n => n.trim()).filter(n => n)
    readonly property var gezogen: karte.o.gezogen.split("\n").filter(n => n)
    readonly property var topf: karte.o.einmal ? namen.filter(n => !gezogen.includes(n)) : namen
    onWasChanged: { augen = []; seite = name = ""; }
    function zufall(n) { return Math.floor(Math.random() * n); }
    function los() { if (rollt.running || was === "namen" && !topf.length) return; dreht = 0; rollt.start(); }
    // Erst ein wenig rollen, dann liegen bleiben; ohne Bewegung sofort.
    Timer {
        id: rollt
        interval: 60; repeat: true; triggeredOnStart: true
        onTriggered: {
            if (feld.was === "wuerfel") feld.augen = Array.from({ length: feld.karte.o.wuerfel }, () => feld.zufall(feld.karte.o.seiten) + 1);
            else if (feld.was === "muenze") feld.seite = feld.zufall(2) ? "Kopf" : "Zahl";
            else feld.name = feld.topf[feld.zufall(feld.topf.length)];
            if (++feld.dreht < 9 && Thema.dauer > 0) return;
            stop();
            if (feld.was === "namen" && feld.karte.o.einmal) feld.karte.setze("gezogen", feld.gezogen.concat([feld.name]).join("\n"));
        }
    }
    spacing: 10
    RowLayout {
        spacing: 4
        Layout.rightMargin: feld.karte.knopfplatz
        Repeater { model: [["wuerfel", "Würfel"], ["muenze", "Münze"], ["namen", "Namen"]]; Knopf { required property var modelData; Layout.fillWidth: true; mittig: true; Layout.preferredWidth: 1; leftPadding: 4; rightPadding: 4; padding: 6; text: modelData[1]; betont: feld.was === modelData[0]; onClicked: feld.karte.setze("was", modelData[0]) } }
    }
    Flow {
        visible: feld.was === "wuerfel"
        Layout.alignment: Qt.AlignHCenter
        Layout.preferredWidth: Math.min(feld.width, feld.karte.o.wuerfel * 68 - 10)
        spacing: 10
        Repeater {
            model: feld.karte.o.wuerfel
            Rectangle {
                id: w
                required property int index
                readonly property int zahl: feld.augen[index] || 5 - index % 5
                // Wo die Augen liegen: Felder eines Rasters von drei mal drei
                readonly property var felder: [[], [4], [0, 8], [0, 4, 8], [0, 2, 6, 8], [0, 2, 4, 6, 8], [0, 2, 3, 5, 6, 8]][zahl] || []
                width: 58; height: 58; radius: 12
                color: "#ffffff"; border.width: 1; border.color: "#33000000"
                rotation: rollt.running ? feld.dreht * 40 + index * 25 : 0
                Behavior on rotation { NumberAnimation { duration: 60; easing.type: Easing.InOutQuad } }
                Repeater { model: feld.karte.o.seiten === 6 ? w.felder : []; Rectangle { required property int modelData; width: 11; height: 11; radius: 8; color: "#20242c"; opacity: feld.augen.length ? 1 : .25; x: 9 + modelData % 3 * 14.5; y: 9 + Math.floor(modelData / 3) * 14.5 } }
                Schrift { visible: feld.karte.o.seiten !== 6 && w.zahl > 0; anchors.centerIn: parent; text: w.zahl; color: "#20242c"; font.pixelSize: 24; font.weight: Font.Bold }
            }
        }
    }
    Schrift { visible: feld.was === "wuerfel" && feld.augen.length > 1; Layout.alignment: Qt.AlignHCenter; text: "Zusammen " + feld.augen.reduce((a, b) => a + b, 0); color: Thema.neben }
    Rectangle {
        visible: feld.was === "muenze"
        Layout.alignment: Qt.AlignHCenter
        implicitWidth: 84; implicitHeight: 84; radius: 42
        color: "#e3b341"; border.width: 4; border.color: "#b98516"
        Schrift { anchors.centerIn: parent; text: feld.seite || "?"; color: "#4a3200"; font.pixelSize: feld.seite ? 19 : 30; font.weight: Font.Bold }
    }
    Schrift { visible: feld.was === "namen" && feld.name !== ""; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; text: feld.name; font.pixelSize: 24; font.weight: Font.DemiBold }
    Eingabe { visible: feld.was === "namen"; Layout.fillWidth: true; placeholderText: "Namen, mit Komma getrennt"; Component.onCompleted: text = feld.karte.o.namen; onTextEdited: feld.karte.setze("namen", text) }
    Knopf { Layout.alignment: Qt.AlignHCenter; betont: true; enabled: feld.was !== "namen" || feld.topf.length > 0; text: feld.was === "wuerfel" ? "Würfeln" : feld.was === "muenze" ? "Werfen" : "Ziehen"; onClicked: feld.los() }
    RowLayout {
        visible: feld.was === "namen" && feld.karte.o.einmal && feld.gezogen.length > 0
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: feld.topf.length ? "Noch " + feld.topf.length + " im Topf" : "Alle waren dran." }
        Knopf { padding: 4; text: "Von vorn"; onClicked: { feld.karte.setze("gezogen", ""); feld.name = ""; } }
    }
}
