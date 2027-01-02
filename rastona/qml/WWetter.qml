import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property var d: karte.daten
    readonly property var ort: karte.o.ort || null
    readonly property bool da: d.jetzt !== undefined && !karte.einstellen && ort !== null
    readonly property string titel: ort ? ort.name : "Wetter"
    // Der Himmel hinter dem Wetter; alle Farben sind dunkel genug für weiße Schrift.
    readonly property bool eigeneFarbe: da
    readonly property var himmel: {
        if (!da) return ["#000000", "#000000"];
        const nass = Worte.wetterart(d.jetzt.code)[2] !== "", grau = d.jetzt.code >= 3;
        return !d.jetzt.tags ? (grau ? ["#1b2233", "#333d52"] : ["#121a3a", "#2c3a72"]) : nass ? ["#2f4459", "#486079"] : grau ? ["#3f5167", "#586a7f"] : ["#1a5aa8", "#2a71c4"];
    }
    readonly property var verlauf: da ? farben : null
    Gradient { id: farben; GradientStop { position: 0; color: feld.himmel[0] } GradientStop { position: 1; color: feld.himmel[1] } }
    readonly property string windmass: ({ kmh: "km/h", ms: "m/s", kn: "Knoten", mph: "mph" })[karte.o.wind]
    readonly property var mess: da && karte.o.messwerte && d.mess ? d.mess : null
    property var treffer: []
    property string hinweis: ""
    spacing: 10

    Connections {
        target: Widgets
        function onOrteGefunden(wer, fehler, orte) {
            if (wer !== feld.karte.kennung) return;
            feld.treffer = orte;
            feld.hinweis = fehler || (orte.length ? "" : "Diesen Ort kenne ich nicht.");
        }
    }
    function suche(ort) {
        if (!ort.trim()) return;
        treffer = [];
        hinweis = "Ich suche …";
        Widgets.ortSuchen(karte.kennung, ort);
    }
    component Hell: Schrift { color: "#ffffff" }

    RowLayout {
        visible: feld.da
        spacing: 12
        WetterBild { implicitWidth: 62; implicitHeight: 62; code: feld.da ? feld.d.jetzt.code : 0; tags: feld.da && feld.d.jetzt.tags }
        Hell { text: feld.da ? feld.d.jetzt.grad + "°" : ""; font.pixelSize: 46; font.weight: Font.Light }
        ColumnLayout {
            spacing: 1
            Hell { Layout.fillWidth: true; text: feld.da ? Worte.wetterart(feld.d.jetzt.code)[0] : ""; font.weight: Font.DemiBold; wrapMode: Text.Wrap }
            Hell { Layout.fillWidth: true; font.pixelSize: 13; wrapMode: Text.Wrap; text: feld.da ? "Fühlt sich an wie " + feld.d.jetzt.gefuehlt + "°\nWind " + feld.d.jetzt.wind + " " + feld.windmass : "" }
        }
    }
    Hell { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; text: feld.da && feld.d.nass && !Worte.wetterart(feld.d.jetzt.code)[2] ? "Ab " + feld.d.nass + " Uhr wird es wahrscheinlich nass." : "" }
    GridLayout {
        visible: feld.mess !== null
        columns: 2
        columnSpacing: 12
        rowSpacing: 2
        Repeater {
            model: feld.mess ? [["Luftfeuchte", feld.mess.feuchte, " %"], ["Luftdruck", feld.mess.druck, " hPa"], ["Böen", feld.mess.boeen, " " + feld.windmass], ["Wind aus", feld.mess.richtung, ""], ["UV-Index heute", feld.mess.uv, ""]].filter(x => x[1] !== null && x[1] !== undefined && x[1] !== "") : []
            Hell { required property var modelData; Layout.fillWidth: true; font.pixelSize: 13; text: modelData[0] + ": " + modelData[1] + modelData[2] }
        }
    }
    RowLayout {
        visible: feld.da
        spacing: 0
        Repeater {
            model: feld.da ? feld.d.stunden : []
            ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.maximumWidth: Number.POSITIVE_INFINITY
                spacing: 4
                Hell { Layout.alignment: Qt.AlignHCenter; text: modelData.uhr; font.pixelSize: 12 }
                WetterBild { Layout.alignment: Qt.AlignHCenter; implicitWidth: 24; implicitHeight: 24; code: modelData.code; tags: modelData.tags }
                Hell { Layout.alignment: Qt.AlignHCenter; text: modelData.grad + "°"; font.pixelSize: 13; font.weight: Font.DemiBold }
                Hell { Layout.alignment: Qt.AlignHCenter; text: modelData.regen === null ? "" : modelData.regen + " %"; font.pixelSize: 12; opacity: modelData.regen >= 20 ? 1 : .75 }
            }
        }
    }
    Rectangle { visible: feld.da; Layout.fillWidth: true; height: 1; color: Qt.rgba(1, 1, 1, .25) }
    ColumnLayout {
        visible: feld.da
        spacing: 4
        Repeater {
            model: feld.da ? feld.d.tage.filter(t => t.tag >= feld.karte.zeit.heute).slice(0, feld.karte.o.tage) : []
            RowLayout {
                required property var modelData
                spacing: 8
                Hell { Layout.fillWidth: true; text: Worte.tagname(modelData.tag, feld.karte.zeit.jetzt).split(",")[0]; font.pixelSize: 13 }
                Hell { text: modelData.regen === null ? "" : modelData.regen + " %"; font.pixelSize: 13; opacity: modelData.regen >= 20 ? 1 : .75 }
                WetterBild { implicitWidth: 20; implicitHeight: 20; code: modelData.code }
                Hell { text: modelData.tief + "°"; Layout.preferredWidth: 30; horizontalAlignment: Text.AlignRight; font.pixelSize: 13; opacity: .85 }
                Hell { text: modelData.hoch + "°"; Layout.preferredWidth: 30; horizontalAlignment: Text.AlignRight; font.pixelSize: 13; font.weight: Font.DemiBold }
            }
        }
    }
    Hell {
        visible: feld.da
        Layout.fillWidth: true
        font.pixelSize: 12
        elide: Text.ElideRight
        text: feld.da && feld.d.stand > 0 && feld.karte.zeit.jetzt.getTime() / 1000 - feld.d.stand > 7200 ? "Stand: " + Worte.vor(feld.d.stand, feld.karte.zeit.jetzt) + "  ·  Daten: Open-Meteo.com" : feld.da ? "Sonne " + feld.d.auf + " bis " + feld.d.unter + "  ·  Daten: Open-Meteo.com" : ""
    }
    Schrift { visible: !feld.da && !feld.karte.einstellen && feld.ort !== null && !!feld.d.laedt; text: "Schaue nach dem Wetter …"; color: Thema.neben }

    ColumnLayout {
        visible: feld.karte.einstellen || feld.ort === null
        spacing: 6
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Für welchen Ort möchtest du das Wetter sehen?"; color: Thema.neben }
        RowLayout {
            Eingabe { id: name; Layout.fillWidth: true; placeholderText: "Ort"; onAccepted: feld.suche(text) }
            Knopf { text: "Suchen"; betont: true; enabled: name.text.trim() !== ""; onClicked: feld.suche(name.text) }
        }
        Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; text: feld.hinweis }
        Repeater {
            model: feld.treffer
            Wahlzeile {
                required property var modelData
                text: modelData.name
                dazu: modelData.wo
                onClicked: {
                    feld.karte.setze("ort", modelData);
                    feld.treffer = [];
                    feld.karte.einstellen = false;
                }
            }
        }
    }
}
