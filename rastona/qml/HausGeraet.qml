import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte
import "Haus.js" as H

// Ein Gerät mit allem, was dazugehört.
ColumnLayout {
    id: g
    required property string kennung
    required property var feld
    property bool allein: false             // eigenes Widget für dieses Gerät: kein Weg zurück
    readonly property QtObject ding: Haus.ding(kennung)
    readonly property var d: ding.json !== "" ? JSON.parse(ding.json) : null
    property bool fein: false
    property var verlauf: null
    readonly property bool mitVerlauf: d !== null && d.verlauf
    spacing: 10
    onMitVerlaufChanged: if (mitVerlauf) Haus.holeVerlauf(kennung, 24)
    Component.onCompleted: if (mitVerlauf) Haus.holeVerlauf(kennung, 24)
    Connections { target: Haus; function onVerlaufDa(id, json) { if (id === g.kennung) g.verlauf = JSON.parse(json); } }

    RowLayout {
        visible: !g.allein
        spacing: 2
        Bildknopf { Layout.leftMargin: -8; bild: "zurueck"; groesse: 18; padding: 8; text: "Zurück"; onClicked: g.feld.offen = "" }
        Schrift { Layout.fillWidth: true; text: g.d ? g.d.name : ""; font.weight: Font.DemiBold; font.pixelSize: 16; elide: Text.ElideRight }
        Item { implicitWidth: g.feld.karte.knopfplatz - 8; implicitHeight: 1 }
    }
    Schrift { visible: g.d === null; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Lädt …" }

    Loader { Layout.fillWidth: true; active: g.d !== null && g.d.art === "vacuum" && g.d.da; visible: active; sourceComponent: HausSauger { d: g.d; feld: g.feld } }

    // ---- Kopf für alles außer Saugern
    RowLayout {
        visible: g.d !== null && !(g.d.art === "vacuum" && g.d.da) && !kopfbild.visible && !kamerabild.visible
        spacing: 12
        Rectangle {
            implicitWidth: 52; implicitHeight: 52; radius: 26
            color: g.d && g.d.an && g.d.farbe !== "" ? g.d.farbe : Qt.alpha(Thema.text, .12)
            Behavior on color { ColorAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            HausZeichen { anchors.centerIn: parent; width: 30; height: 30; name: g.d ? g.d.zeichen : ""; farbe: g.d && g.d.an && g.d.farbe !== "" ? H.kontrast(parent.color) : Thema.text }
        }
        ColumnLayout {
            spacing: 0
            Schrift { Layout.fillWidth: true; text: g.d ? g.d.kopf || H.zustand(g.d, g.feld.karte.zeit.jetzt) : ""; font.pixelSize: g.mitVerlauf && text.length < 12 ? 24 : 19; font.weight: Font.DemiBold; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
            Schrift { visible: text !== ""; Layout.fillWidth: true; text: g.d ? [g.d.raumname, g.d.seit ? Worte.vor(g.d.seit, g.feld.karte.zeit.jetzt) : ""].filter(t => t !== "").join(" · ") : ""; font.pixelSize: 13; color: Thema.neben; elide: Text.ElideRight }
        }
    }
    // ---- Kamera, Bild, Musik
    Rectangle {
        id: kopfbild
        visible: g.d !== null && !!g.d.hatbild && g.d.art !== "person" && g.d.art !== "camera" && foto.status === Image.Ready
        Layout.fillWidth: true
        implicitHeight: g.d && g.d.art === "media_player" ? 190 : foto.implicitWidth > 0 ? Math.min(420, width * foto.implicitHeight / foto.implicitWidth) : width * .56
        radius: Math.min(Thema.ecke + 3, 12)
        color: "#1b1f24"
        clip: true
        Image {
            id: foto
            anchors.fill: parent
            fillMode: g.d && g.d.art === "media_player" ? Image.PreserveAspectCrop : Image.PreserveAspectFit
            Accessible.role: Accessible.Graphic
            Accessible.name: g.d ? g.d.name : ""
        }
        Image { visible: false; asynchronous: true; source: g.d ? H.datei(g.d.bild) : ""; onStatusChanged: if (status === Image.Ready) foto.source = source }      // erst laden, dann tauschen: kein Flackern
        Schrift { visible: foto.status !== Image.Ready; anchors.centerIn: parent; color: "white"; text: "Hole das Bild …" }
        Rectangle {
            visible: g.d !== null && !!g.d.musik
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: 76
            gradient: Gradient { GradientStop { position: 0; color: "transparent" } GradientStop { position: 1; color: "#d9000000" } }
        }
    }
    HausKamera {
        id: kamerabild
        visible: g.d !== null && g.d.art === "camera" && !!g.d.hatbild
        ding: visible ? Haus.ding(g.kennung) : null
        Layout.fillWidth: true
        implicitHeight: Math.max(60, Math.min(g.feld.karte.schreibtisch ? 1200 : 420, width / form))      // nie 0, sonst ordnet das Layout nichts an
    }
    HausKameraknoepfe { visible: kamerabild.visible && g.d !== null && (!!g.d.licht || g.d.sprechen); Layout.fillWidth: true; kennung: g.kennung; d: g.d }
    ColumnLayout {
        visible: g.d !== null && !!g.d.musik
        spacing: 2
        Schrift { Layout.fillWidth: true; text: g.d && g.d.musik ? g.d.musik.titel : ""; font.weight: Font.DemiBold; elide: Text.ElideRight }
        Schrift { visible: text !== ""; Layout.fillWidth: true; text: g.d && g.d.musik ? g.d.musik.wer : ""; font.pixelSize: 13; color: Thema.neben; elide: Text.ElideRight }
        RowLayout {
            id: lauf
            readonly property var m: g.d && g.d.musik ? g.d.musik : ({ laenge: 0, pos: 0, spielt: false, stand: 0 })
            readonly property real stelle: Math.min(m.laenge, m.pos + (m.spielt && m.stand ? g.feld.karte.zeit.jetzt.getTime() / 1000 - m.stand : 0))
            visible: m.laenge > 0
            spacing: 8
            Schrift { text: H.dauer(lauf.stelle); font.pixelSize: 13; color: Thema.neben }
            Rectangle { Layout.fillWidth: true; implicitHeight: 4; radius: 2; color: Qt.alpha(Thema.text, .18); Rectangle { height: 4; radius: 2; color: Thema.akzent; width: lauf.m.laenge > 0 ? parent.width * Math.max(0, lauf.stelle) / lauf.m.laenge : 0 } }
            Schrift { text: H.dauer(lauf.m.laenge); font.pixelSize: 13; color: Thema.neben }
        }
    }
    HausVerlauf { visible: g.verlauf !== null && g.verlauf.punkte.length > 0 && g.verlauf.bis - g.verlauf.punkte[0][0] > 7200; Layout.fillWidth: true; punkte: g.verlauf ? g.verlauf.punkte : []; ab: g.verlauf ? g.verlauf.ab : 0; bis: g.verlauf ? g.verlauf.bis : 0; schalter: g.d !== null && g.d.art === "binary_sensor"; farbe: g.d && g.d.farbe !== "" ? g.d.farbe : Thema.akzent }

    // ---- Regler. Die Zahl der Felder bleibt meist gleich, dann ändern sich nur ihre Werte.
    Repeater {
        model: g.d ? g.d.felder.length : 0
        HausFeld { required property int index; Layout.fillWidth: true; f: g.d && g.d.felder[index] ? g.d.felder[index] : ({ art: "" }); kennung: g.kennung; feld: g.feld }
    }
    Schrift { visible: g.d !== null && !g.d.da; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Home Assistant erreicht dieses Gerät gerade nicht. Ist es an und hat Strom?" }

    // ---- Was am selben Gerät hängt
    Schrift { visible: teile.count > 0; Layout.topMargin: 4; text: "Gehört dazu"; font.weight: Font.DemiBold; font.pixelSize: 13 }
    Repeater {
        id: teile
        model: g.d ? g.d.teile.filter(t => !(g.d.sauger && t === g.d.sauger.karte)) : []
        HausTeil { required property string modelData; Layout.fillWidth: true; kennung: modelData; feld: g.feld }
    }
    Knopf { visible: g.d !== null && g.d.fein.length > 0; padding: 6; bild: g.fein ? "hoch" : "runter"; text: "Einstellungen und Messwerte"; onClicked: g.fein = !g.fein }
    Repeater {
        model: g.d && g.fein ? g.d.fein : []
        HausTeil { required property string modelData; Layout.fillWidth: true; kennung: modelData; feld: g.feld }
    }
    onFeinChanged: feld.feinOffen = fein
    Flow {
        visible: g.d !== null && !g.allein
        Layout.fillWidth: true
        Layout.topMargin: 4
        spacing: 6
        Knopf { padding: 6; bild: g.feld.istFavorit(g.kennung) ? "sternvoll" : "stern"; text: g.feld.istFavorit(g.kennung) ? "Aus den Favoriten nehmen" : "Zu den Favoriten"; onClicked: g.feld.favorit(g.kennung) }
        Knopf { padding: 6; bild: "nadel"; text: "Als eigenes Widget"; onClicked: { Widgets.neuMit("haus", JSON.stringify({ geraet: g.kennung })); g.feld.offen = ""; } }
        Knopf { visible: Widgets.allgemein.bastler; padding: 6; text: "In Home Assistant zeigen"; onClicked: Haus.oeffne(g.d.geraet !== "" ? "/config/devices/device/" + g.d.geraet : "/history?entity_id=" + g.kennung) }
    }
}
