import QtQuick
import QtQuick.Layouts
import "Haus.js" as H

// Der Saugroboter: wo er ist, was er tut, seine Karte, und welche Räume er in welcher Reihenfolge saugen soll.
ColumnLayout {
    id: s
    required property var d
    required property var feld
    readonly property var v: d.sauger
    readonly property bool faehrt: v.lage === "cleaning" || v.lage === "returning"
    readonly property color farbe: v.lage === "error" ? "#e0533d" : v.lage === "returning" ? "#e39a13" : v.lage === "cleaning" ? "#17a2b8" : Qt.alpha(Thema.text, .5)
    property var raeume: []                 // angetippt, in dieser Reihenfolge
    readonly property var karte: v.karte !== "" ? Haus.ding(v.karte) : null
    readonly property var bild: karte && karte.json !== "" ? JSON.parse(karte.json) : null
    property bool gross: false
    // Bewegung nur eine Weile und wenn die Maus darüber ist: Ein Bild, das sich stundenlang neu zeichnet, kostet Akku.
    property bool munter: true
    readonly property bool bewegt: Thema.dauer > 0 && (munter || maus.hovered)
    readonly property string lage: v.lage
    onLageChanged: { munter = true; ruhe.restart(); }
    Timer { id: ruhe; interval: 25000; running: true; onTriggered: s.munter = false }
    spacing: 10

    // ---- Bühne: Der Roboter fährt, lädt oder steckt fest
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 104
        radius: Math.min(Thema.ecke + 3, 12)
        color: Qt.alpha(s.farbe, .13)
        clip: true
        Accessible.role: Accessible.StaticText
        Accessible.name: s.d.text + (s.v.akku >= 0 ? ", Akku " + s.v.akku + " %" : "")
        HoverHandler { id: maus }
        // Staub, den er wegsaugt
        Repeater {
            model: 14
            Rectangle {
                id: krume
                required property int index
                readonly property real mitte: roboter.x + roboter.width / 2
                x: 16 + (index * 67) % Math.max(1, buehne.width - 20)
                y: 76 + (index * 29) % 20
                width: 2 + index % 3; height: width; radius: width / 2
                color: Qt.alpha(Thema.text, .4)
                visible: s.v.lage === "cleaning"
                opacity: Math.abs(x - mitte) < 40 ? 0 : 1
                Behavior on opacity { NumberAnimation { duration: krume.opacity > 0 ? 150 : 1800; easing.type: Easing.InOutQuad } }
            }
        }
        Item { id: buehne; anchors { left: parent.left; top: parent.top; bottom: parent.bottom; right: stand.left; rightMargin: 4 } }
        // Die Station
        Rectangle { visible: s.v.lage === "docked" || s.v.lage === "returning"; x: 8; y: 26; width: 12; height: 56; radius: 5; color: Qt.alpha(Thema.text, .3); Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 8; width: 4; height: 4; radius: 2; color: "#2ba56b" } }
        Item {
            id: roboter
            readonly property real weg: Math.max(20, buehne.width - width - 8)
            property real t: 0
            x: s.v.lage === "docked" ? 16 : s.faehrt && s.bewegt ? 16 + t * (weg - 16) : weg / 2
            y: 18
            width: 72; height: 72
            Behavior on x { enabled: !fahrt.running; NumberAnimation { duration: Thema.dauer * 3; easing.type: Easing.InOutQuad } }
            SequentialAnimation on t {
                id: fahrt
                running: s.faehrt && s.bewegt
                loops: Animation.Infinite
                NumberAnimation { to: s.v.lage === "returning" ? 0 : 1; duration: 4200; easing.type: Easing.InOutSine }
                NumberAnimation { to: s.v.lage === "returning" ? .5 : 0; duration: 4200; easing.type: Easing.InOutSine }
            }
            SequentialAnimation on rotation {
                running: s.v.lage === "error" && s.bewegt
                loops: Animation.Infinite
                onStopped: roboter.rotation = 0
                NumberAnimation { to: 6; duration: 80 }
                NumberAnimation { to: -6; duration: 160 }
                NumberAnimation { to: 0; duration: 80 }
                PauseAnimation { duration: 1800 }
            }
            // Bürsten
            Repeater {
                model: [[58, 8], [58, 56]]
                Item {
                    required property var modelData
                    x: modelData[0]; y: modelData[1]
                    width: 8; height: 8
                    Repeater { model: 3; Rectangle { required property int index; x: 4; y: 3; width: 13; height: 2; radius: 1; color: Qt.alpha(Thema.text, .5); transformOrigin: Item.Left; rotation: index * 120 } }
                    RotationAnimation on rotation { running: s.v.lage === "cleaning" && s.bewegt; from: 0; to: 360; duration: 500; loops: Animation.Infinite }
                }
            }
            Rectangle { x: 3; y: 6; width: 66; height: 66; radius: 33; color: "#40000000" }
            Rectangle {
                x: 3; y: 3; width: 66; height: 66; radius: 33
                gradient: Gradient { GradientStop { position: 0; color: "#ffffff" } GradientStop { position: 1; color: "#cfd6de" } }
                border { width: 2; color: "#aab4bf" }
                Rectangle { anchors.centerIn: parent; width: 50; height: 50; radius: 25; color: "transparent"; border { width: 1; color: "#c3cbd4" } }
                Rectangle {
                    anchors.centerIn: parent
                    width: 24; height: 24; radius: 12
                    gradient: Gradient { GradientStop { position: 0; color: "#4a5563" } GradientStop { position: 1; color: "#2a323c" } }
                    Rectangle { x: 11; y: 3; width: 2; height: 9; radius: 1; color: "#8fd3ff"; transformOrigin: Item.Bottom; RotationAnimation on rotation { running: s.faehrt && s.bewegt; from: 0; to: 360; duration: 1100; loops: Animation.Infinite } }
                }
                Rectangle {
                    x: 52; y: 30; width: 6; height: 6; radius: 3
                    color: s.v.lage === "docked" ? "#2ba56b" : s.v.lage === "error" ? "#e0533d" : "#17a2b8"
                    SequentialAnimation on opacity { running: s.v.lage === "docked" && s.bewegt; loops: Animation.Infinite; NumberAnimation { to: .25; duration: 1400 } NumberAnimation { to: 1; duration: 1400 } }
                }
            }
        }
        ColumnLayout {
            id: stand
            anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
            width: 116
            spacing: 6
            Schrift { Layout.fillWidth: true; horizontalAlignment: Text.AlignRight; text: s.d.text; font.pixelSize: 16; font.weight: Font.DemiBold; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
            RowLayout {
                visible: s.v.akku >= 0
                Layout.alignment: Qt.AlignRight
                spacing: 6
                Rectangle {
                    implicitWidth: 30; implicitHeight: 14; radius: 4
                    color: "transparent"
                    border { width: 1.5; color: Qt.alpha(Thema.text, .6) }
                    Rectangle { x: 2.5; y: 2.5; height: 9; radius: 2; width: 25 * Math.max(0, s.v.akku) / 100; color: s.v.akku <= 20 ? "#e0533d" : "#2ba56b" }
                }
                Schrift { text: s.v.akku + "\u202f%"; font.pixelSize: 13 }
            }
        }
    }
    Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; text: s.v.fehler; color: "#e0533d"; font.weight: Font.DemiBold }

    // ---- Karte
    Rectangle {
        id: rahmen
        readonly property bool quer: ["90", "270"].includes(s.feld.karte.o.drehen)
        readonly property real verhaeltnis: plan.implicitWidth > 0 ? (quer ? plan.implicitWidth / plan.implicitHeight : plan.implicitHeight / plan.implicitWidth) : .6
        visible: plan.status === Image.Ready
        Layout.fillWidth: true
        implicitHeight: Math.min(s.gross ? 900 : 230, width * verhaeltnis)
        radius: Math.min(Thema.ecke + 3, 12)
        color: Qt.alpha(Thema.text, .06)
        clip: true
        Image {
            id: plan
            anchors.centerIn: parent
            width: rahmen.quer ? parent.height - 8 : parent.width - 8
            height: rahmen.quer ? parent.width - 8 : parent.height - 8
            rotation: Number(s.feld.karte.o.drehen)
            fillMode: Image.PreserveAspectFit
            smooth: true
            Accessible.role: Accessible.Graphic
            Accessible.name: "Karte vom Saugroboter"
        }
        Image { visible: false; asynchronous: true; source: s.bild ? H.datei(s.bild.bild) : ""; onStatusChanged: if (status === Image.Ready) plan.source = source }
        Bildknopf { visible: rahmen.width * rahmen.verhaeltnis > 230; anchors { right: parent.right; bottom: parent.bottom; margins: 4 } bild: s.gross ? "hoch" : "runter"; groesse: 14; padding: 6; text: s.gross ? "Karte kleiner" : "Karte größer"; onClicked: s.gross = !s.gross }
    }

    // ---- Räume
    ColumnLayout {
        visible: s.v.raeume.length > 0
        spacing: 6
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; text: s.raeume.length ? "In dieser Reihenfolge:" : "Nur einzelne Räume? Tippe sie an:"; font.pixelSize: 13; color: Thema.neben }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                model: s.v.raeume
                HausMarke {
                    required property var modelData
                    readonly property int platz: s.raeume.indexOf(modelData.id)
                    text: modelData.name
                    zahl: platz >= 0 ? String(platz + 1) : ""
                    gewaehlt: platz >= 0
                    onClicked: s.raeume = platz >= 0 ? s.raeume.filter(r => r !== modelData.id) : s.raeume.concat([modelData.id])
                }
            }
        }
        Knopf {
            visible: s.raeume.length > 0
            Layout.fillWidth: true
            betont: true
            mittig: true
            bild: "spiel"
            text: s.raeume.length === 1 ? "Diesen Raum saugen" : "Diese Räume saugen"
            onClicked: { s.feld.ruf(s.d.id, ["vacuum", "clean_area", "cleaning_area_id", {}], s.raeume); s.raeume = []; }
        }
    }
    ColumnLayout {
        visible: s.v.zuordnen
        spacing: 4
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Dieser Sauger kann einzelne Räume saugen. Dafür muss Home Assistant einmal wissen, welcher Raum auf seiner Karte welcher ist." }
        Knopf { text: "In Home Assistant festlegen"; padding: 6; onClicked: Haus.oeffne(s.d.geraet !== "" ? "/config/devices/device/" + s.d.geraet : "/config/entities") }
    }
}
