import QtQuick
import QtQuick.Window

// Hintergrundbild auf jedem Bildschirm und die Dateien vom Schreibtisch.
Window {
    id: grund
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnBottomHint
    title: "Schreibtisch"
    readonly property alias widgets: tischwidgets
    color: R.werte["grund.farbe"]
    readonly property var arten: ({ ganz: Image.PreserveAspectFit, strecken: Image.Stretch, mitte: Image.Pad, kacheln: Image.Tile })
    readonly property string eigene: K.eigenesBild !== "" && R.werte["grund.lage"] in arten ? K.eigenesBild : ""
    readonly property var szene: Grund.szene ? JSON.parse(Grund.szene) : null
    Repeater {
        model: K.lage.tisch
        Item {
            id: schirm
            required property var modelData
            required property int index
            readonly property bool laeuft: Grund.laeuft[index] === true
            x: modelData.x
            y: modelData.y
            width: modelData.width
            height: modelData.height
            clip: true
            Image {
                anchors.fill: parent
                source: grund.eigene || "image://rastona/grund/" + K.lage.stand
                fillMode: grund.eigene ? grund.arten[R.werte["grund.lage"]] : Image.PreserveAspectCrop
                clip: true
                // Ein Foto bewegt sich wie bei einer langsamen Kamerafahrt; es füllt dabei immer den Bildschirm.
                scale: 1 + .035 * (1 - Math.cos(schirm.weit))
                transformOrigin: Item.TopLeft
                transform: Translate { x: -schirm.width * .035 * (1 - Math.cos(schirm.weit)); y: -schirm.height * .02 * (1 - Math.cos(schirm.weit)) }
            }
            readonly property real weit: grund.szene && grund.szene.art === "fahrt" && bewegt.item ? bewegt.item.zeit / 45 * Math.PI : 0
            AnimatedImage {
                anchors.fill: parent
                source: grund.szene && grund.szene.art === "film" ? K.eigenesBild : ""
                visible: status === Image.Ready
                fillMode: grund.arten[R.werte["grund.lage"]] === undefined ? Image.PreserveAspectCrop : grund.arten[R.werte["grund.lage"]]
                cache: false
                paused: !schirm.laeuft
                speed: R.werte["grund.tempo"] / 100
            }
            Loader {
                id: bewegt
                anchors.fill: parent
                active: R.werte["grund.bewegt"] !== "aus"
                sourceComponent: Bewegt { laeuft: schirm.laeuft; motiv: R.werte["grund.bewegt"]; szene: grund.szene }
            }
        }
    }
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onPressed: { K.klappe_zu(); gitter.currentIndex = -1; }
        property int gerollt: 0
        onWheel: rad => {
            if (!R.werte["flaeche.rad"]) return;
            gerollt += rad.angleDelta.y;
            if (Math.abs(gerollt) >= 120) {
                K.tue(gerollt > 0 ? "flaeche-zurueck" : "flaeche-vor");
                gerollt = 0;
            }
        }
        onClicked: e => {
            if (e.button === Qt.RightButton) {
                const s = K.lage.tisch.find(s => e.x >= s.x && e.x < s.x + s.width && e.y >= s.y && e.y < s.y + s.height) || K.lage.tisch[0];
                const ort = [s.echtx + e.x - s.x, s.echty + e.y - s.y];
                const ordner = Tisch.gibtEs() ? [
                    { name: "Neuer Ordner", bild: "plus", tun: () => Tisch.neuerOrdner() },
                    { name: "Einfügen", bild: "einfuegen", tun: () => Tisch.einfuegen(), aktiv: Tisch.kannEinfuegen() },
                    { trenner: true }] : [];
                K.menueGezeigt({ zeilen: ordner.concat([
                    { name: "Widget hinzufügen …", bild: "plus", tun: () => Widgets.waehleFuerTisch() },
                    ...(Widgets.amRand ? [{ name: Widgets.randZu ? "Widgets am Rand zeigen" : "Widgets am Rand verstecken", bild: "randleiste", tun: "randwidgets" }] : []),
                    { name: "Setups …", tun: "setups", bild: "stapel" },
                    { name: "Bildschirme einstellen …", tun: "einstellungen-bildschirm", bild: "monitor" },
                    { name: "Skin wählen …", tun: "skins", bild: "pinsel" },
                    { name: "Hintergrundbild …", tun: "einstellungen-hintergrund", bild: "bild" },
                    { name: "Alle Einstellungen …", tun: "einstellungen", bild: "zahnrad" },
                    { trenner: true },
                    { name: "Trick-Sammlung", tun: "tricks", bild: "stern" },
                    { name: "Tastaturkarte", tun: "karte", bild: "tastatur" }]) }, ort[0], ort[1]);
            }
        }
    }
    GridView {
        id: gitter
        visible: R.werte["grund.symbole"]
        x: K.lage.tischx + 10
        y: K.lage.tischy + 10
        height: K.lage.frei.height - 20
        width: Math.min(K.lage.frei.width - 20, Math.ceil(count / Math.max(1, Math.floor(height / cellHeight))) * cellWidth)
        flow: GridView.FlowTopToBottom
        interactive: false
        cellWidth: 104
        cellHeight: 104
        currentIndex: -1
        model: K.schreibtisch
        delegate: Item {
            id: datei
            required property var modelData
            required property int index
            width: gitter.cellWidth
            height: gitter.cellHeight
            Accessible.role: Accessible.Button
            Accessible.name: modelData.name
            Accessible.onPressAction: K.oeffneDatei(modelData.pfad)
            Rectangle {
                anchors.fill: parent
                anchors.margins: 4
                radius: 8
                color: Qt.alpha(K.hellerGrund ? "#14202a" : "white", gitter.currentIndex === datei.index ? .26 : zeiger.containsMouse ? .13 : 0)
            }
            Bild { anchors.horizontalCenter: parent.horizontalCenter; y: 10; width: 48; height: 48; symbol: datei.modelData.bild }
            Text {
                y: 62
                width: parent.width - 10
                anchors.horizontalCenter: parent.horizontalCenter
                text: datei.modelData.name.replace(/\.(?=[^.]+$)/, "\u200b.")       // ein zu langer Name bricht vor der Endung um, nicht mitten darin
                textFormat: Text.PlainText
                color: K.hellerGrund ? "#14202a" : "white"
                style: K.hellerGrund ? Text.Normal : Text.Outline
                styleColor: Qt.rgba(0, 0, 0, .55)
                font.family: Thema.schriftart
                font.pixelSize: 13
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
            }
            MouseArea {
                id: zeiger
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                onPressed: { K.klappe_zu(); gitter.currentIndex = datei.index; }
                onClicked: e => {
                    if (e.button !== Qt.RightButton) return;
                    const p = mapToGlobal(e.x, e.y), pfad = datei.modelData.pfad;
                    K.menueGezeigt({ zeilen: [
                        { name: "Öffnen", bild: "ordner", tun: () => K.oeffneDatei(pfad) },
                        { trenner: true },
                        { name: "Ausschneiden", bild: "schere", tun: () => Tisch.kopiere(pfad, true) },
                        { name: "Kopieren", bild: "ablage", tun: () => Tisch.kopiere(pfad, false) },
                        { name: "Umbenennen …", bild: "stift", tun: () => Tisch.umbenennen(pfad) },
                        { trenner: true },
                        { name: "In den Papierkorb", bild: "muell", tun: () => Tisch.wegwerfen(pfad) }] }, p.x, p.y);
                }
                onDoubleClicked: e => { if (e.button === Qt.LeftButton) K.oeffneDatei(datei.modelData.pfad); }
            }
        }
    }
    SchreibtischWidgets { id: tischwidgets; anchors.fill: parent }
    // Nach dem Anmelden hellt sich der Schreibtisch aus dem Schwarz auf, statt auf einmal dazustehen.
    Rectangle {
        id: nacht
        anchors.fill: parent
        color: "black"
        visible: opacity > 0
        NumberAnimation on opacity { id: morgen; running: false; from: 1; to: 0; duration: 4 * Thema.dauer; easing.type: Easing.InOutQuad }
    }
    Connections { target: grund; enabled: !morgen.running && nacht.opacity === 1; function onFrameSwapped() { morgen.start(); } }
}
