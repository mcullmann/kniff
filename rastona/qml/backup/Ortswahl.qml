import QtQuick
import QtQuick.Layouts
import "../dateien"

// Wohin? Zuerst die angesteckten Platten; anderes nur auf Wunsch
ColumnLayout {
    id: o
    property var ziel: null         // {art, uuid, name} oder {art, pfad} oder {art, ort, umgebung}
    property bool andere: false
    property bool suche: false      // sucht ein vorhandenes Backup, statt eins anzulegen
    readonly property var w: D.w
    function leere() { ziel = null; andere = false; adresse.text = ""; schluessel.text = ""; }
    function merke() { if (adresse.text.trim()) o.ziel = { art: "fern", ort: adresse.text, umgebung: schluessel.text }; else if (o.ziel && o.ziel.art === "fern") o.ziel = null; }
    spacing: 8
    Timer { interval: 2500; running: o.visible; repeat: true; triggeredOnStart: true; onTriggered: D.sucheLaufwerke() }
    Connections { target: D; function onGewaehlt(wofuer, pfad) { if (wofuer === "ort" && o.visible) o.ziel = { art: "ordner", pfad: pfad, name: pfad.split("/").pop() }; } }

    Karte {
        visible: o.w.laufwerke.length === 0
        RowLayout {
            spacing: 16
            Z { width: 34; height: 34; zeichen: "platte"; strich: 1.3; farbe: F.akzentwort }
            Absatz { text: "Stecke jetzt eine USB-Platte oder einen großen USB-Stick an. Sie erscheint dann von selbst hier." }
        }
    }
    Repeater {
        model: o.w.laufwerke
        Wahl {
            required property var modelData
            zeichen: "platte"; name: modelData.name
            hilfe: modelData.text + (modelData.fest ? ", eingebaut" : "")
            enabled: !modelData.nurlesen || o.suche
            an: !!o.ziel && o.ziel.uuid === modelData.uuid
            onGeklickt: o.ziel = { art: "laufwerk", uuid: modelData.uuid, name: modelData.name }
        }
    }
    Absatz { visible: o.w.laufwerke.length > 0 && !o.suche; color: F.neben; font.pixelSize: 13; text: "Was schon auf der Platte ist, bleibt unberührt. Rastona legt nur einen neuen Ordner „Rastona-Backup“ an." }
    Taster { visible: !o.andere; Layout.leftMargin: -8; zeichen: "mehr"; wort: "Anderer Ort"; onClicked: o.andere = true }
    Wahl {
        visible: o.andere
        zeichen: "ordner"; name: o.ziel && o.ziel.art === "ordner" ? o.ziel.pfad : "Ein Ordner oder Netzlaufwerk …"
        hilfe: an && D.gleichePlatte(o.ziel.pfad) && !o.suche ? "Achtung: Der Ordner liegt auf derselben Platte wie deine Dateien. Geht sie kaputt, ist auch das Backup weg." : "Zum Beispiel ein eingehängter Speicher im Heimnetz"
        an: !!o.ziel && o.ziel.art === "ordner"
        onGeklickt: D.frageOrdner("ort", "Wohin mit dem Backup?")
    }
    Karte {
        visible: o.andere
        abstand: 8
        T { text: "Speicher im Netz (für Experten)"; font.weight: Font.DemiBold }
        Feld { id: adresse; Layout.fillWidth: true; placeholderText: "sftp:name@server:/backup  ·  rest:https://…  ·  s3:…  ·  b2:…  ·  rclone:…"; onTextChanged: o.merke() }
        Rectangle {
            Layout.fillWidth: true; implicitHeight: 62; radius: F.klein; color: F.karte; border.width: schluessel.activeFocus ? 2 : 1; border.color: schluessel.activeFocus ? F.akzent : F.linie
            TextEdit { id: schluessel; anchors { fill: parent; margins: 8 } clip: true; color: F.text; font.family: "monospace"; font.pixelSize: 13; selectByMouse: true; onTextChanged: o.merke() }
            T { visible: schluessel.text === ""; x: 9; y: 9; color: F.neben; font.pixelSize: 13; text: "Zugangsdaten, je Zeile NAME=WERT, zum Beispiel AWS_ACCESS_KEY_ID=…" }
        }
        Absatz { color: F.neben; font.pixelSize: 13; text: "Adresse und Zugangsdaten kommen in den Schlüsselbund. Bei sftp meldet sich dein SSH-Schlüssel an; verbinde dich vorher einmal im Terminal." }
    }
}
