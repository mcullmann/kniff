import QtQuick
import QtQuick.Layouts
import ".."

// Bluetooth: oben der Rechner selbst, darunter eigene Geräte als Kacheln und alles, was gerade in der Nähe ist.
Column {
    id: seite
    readonly property var stand: Funk.stand
    readonly property var eigene: Funk.eigene
    readonly property var fremde: Funk.fremde
    property string offen: ""       // Kachel, deren Möglichkeiten zu sehen sind
    property bool vergessen: false  // fragt gerade nach
    readonly property var gewaehlt: Funk.geraete.find(g => g.pfad === offen && g.gekoppelt) || null
    spacing: 20
    Component.onCompleted: Funk.oeffne(true)
    Component.onDestruction: Funk.oeffne(false)
    onOffenChanged: vergessen = false

    // ---- Kopf
    Rectangle {
        width: parent.width
        height: 148
        radius: Thema.karte
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.tint(Thema.grund, Qt.alpha(Thema.akzent, seite.stand.an ? .55 : .12)) }
            GradientStop { position: 1; color: Qt.tint(Thema.grund, Qt.alpha(Thema.akzent, seite.stand.an ? .14 : .05)) }
        }
        border.width: 1
        border.color: Qt.alpha(Thema.text, .1)
        clip: true
        Item {
            id: funkturm
            x: 24; width: 92; height: 92
            anchors.verticalCenter: parent.verticalCenter
            Repeater {
                model: 3
                Rectangle {
                    required property int index
                    anchors.centerIn: parent
                    width: 64; height: 64; radius: 32
                    color: "transparent"
                    border.width: 2
                    border.color: Thema.akzent
                    opacity: 0
                    id: ring
                    SequentialAnimation {
                        running: seite.stand.sucht && !R.werte["hilfe.ruhe"]
                        loops: Animation.Infinite
                        onRunningChanged: if (!running) ring.opacity = 0
                        PauseAnimation { duration: ring.index * 700 }
                        ParallelAnimation {
                            NumberAnimation { target: ring; property: "scale"; from: 1; to: 2.3; duration: 2100; easing.type: Easing.OutQuad }
                            NumberAnimation { target: ring; property: "opacity"; from: .6; to: 0; duration: 2100 }
                        }
                        PauseAnimation { duration: (2 - ring.index) * 700 }
                    }
                }
            }
            Rectangle {
                anchors.centerIn: parent
                width: 64; height: 64; radius: 32
                color: seite.stand.an ? Thema.akzent : Qt.alpha(Thema.text, .15)
                Behavior on color { ColorAnimation { duration: 200; easing.type: Easing.InOutQuad } }
                Bild { anchors.centerIn: parent; width: 32; height: 32; zeichen: "bluetooth"; farbe: seite.stand.an ? Thema.akzenttext : Thema.text }
            }
        }
        ColumnLayout {
            anchors { left: funkturm.right; right: schalter.left; leftMargin: 20; rightMargin: 12; verticalCenter: parent.verticalCenter }
            spacing: 4
            Schrift { Layout.fillWidth: true; elide: Text.ElideRight; font.pixelSize: 20; font.weight: Font.DemiBold; text: !seite.stand.da ? "Kein Bluetooth gefunden" : seite.stand.an ? "Bluetooth ist an" : "Bluetooth ist aus" }
            Schrift {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: Qt.alpha(Thema.text, .8)
                text: seite.stand.meldung || (!seite.stand.da ? "Dieser Rechner hat keinen Bluetooth-Funk, oder er ist im BIOS abgeschaltet."
                    : !seite.stand.an ? "Schalte es ein, um Kopfhörer, Maus oder Handy zu verbinden."
                    : (seite.stand.verbunden ? (seite.stand.verbunden === 1 ? "1 Gerät verbunden" : seite.stand.verbunden + " Geräte verbunden") : "Nichts verbunden") + (seite.stand.sucht ? " · sucht gerade" : ""))
            }
        }
        Umschalter {
            id: schalter
            visible: seite.stand.da
            enabled: !seite.stand.wechselt
            anchors { right: parent.right; rightMargin: 24; verticalCenter: parent.verticalCenter }
            scale: 1.25
            checked: seite.stand.an
            Accessible.name: "Bluetooth"
            onToggled: Funk.schalte(checked)
        }
    }

    // ---- Frage beim Koppeln
    Rectangle {
        id: frage
        readonly property var f: Funk.frage
        visible: !!f
        width: parent.width
        height: fragefeld.implicitHeight + 44
        radius: Thema.karte
        color: Qt.tint(Thema.grund, Qt.alpha(Thema.akzent, .22))
        border.width: 2
        border.color: Thema.akzent
        onVisibleChanged: if (visible) (f.art === "eingabe" ? codefeld : jaknopf).forceActiveFocus()
        Column {
            id: fragefeld
            anchors { left: parent.left; right: parent.right; margins: 24; verticalCenter: parent.verticalCenter }
            spacing: 12
            Schrift {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                font.pixelSize: 16
                text: !frage.f ? "" : { vergleich: "Steht auf „" + frage.f.name + "“ dieselbe Zahl?", zeige: "Tippe diese Zahl auf „" + frage.f.name + "“ und drücke dort Eingabe.",
                        eingabe: "Welchen Code zeigt „" + frage.f.name + "“? Oft ist es 0000 oder 1234.", erlaube: "„" + frage.f.name + "“ möchte sich verbinden. Kennst du das Gerät?" }[frage.f.art]
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 8
                Repeater {
                    model: frage.f ? frage.f.code.split("") : []
                    Rectangle {
                        required property string modelData
                        width: 42; height: 54; radius: Thema.kaertchen
                        color: Qt.alpha(Thema.text, .12)
                        Schrift { anchors.centerIn: parent; text: parent.modelData; font.pixelSize: 30; font.weight: Font.Bold }
                    }
                }
            }
            Eingabe { id: codefeld; visible: !!frage.f && frage.f.art === "eingabe"; anchors.horizontalCenter: parent.horizontalCenter; width: 180; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 20; onVisibleChanged: text = ""; onAccepted: if (text) Funk.antworte(true, text) }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 10
                Knopf { text: frage.f && frage.f.art === "zeige" ? "Abbrechen" : "Nein"; onClicked: Funk.antworte(false, "") }
                Knopf { id: jaknopf; visible: !!frage.f && frage.f.art !== "zeige"; text: frage.f && frage.f.art === "eingabe" ? "Weiter" : "Ja"; betont: true; onClicked: Funk.antworte(true, codefeld.text) }
            }
        }
    }

    // ---- Eigene Geräte
    Column {
        visible: seite.stand.an && seite.eigene.count > 0
        width: parent.width
        spacing: 10
        Schrift { text: "Deine Geräte"; font.weight: Font.DemiBold }
        Grid {
            id: kacheln
            width: parent.width
            columns: Math.max(1, Math.floor((width + 12) / 236))
            spacing: 12
            Repeater {
                model: seite.eigene
                Rectangle {
                    id: kachel
                    required property var model
                    readonly property var modelData: model.g
                    readonly property bool auf: seite.offen === modelData.pfad
                    width: (kacheln.width - (kacheln.columns - 1) * 12) / kacheln.columns
                    height: 126
                    radius: Thema.karte
                    color: modelData.verbunden ? Qt.tint(Thema.grund, Qt.alpha(Thema.akzent, .26)) : Qt.alpha(Thema.text, zeiger.containsMouse ? .1 : .055)
                    border.width: activeFocus || auf ? 2 : 1
                    border.color: activeFocus || auf ? Thema.akzent : Qt.alpha(Thema.text, .09)
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.name + (modelData.verbunden ? ", verbunden" : "")
                    function druecke() { seite.offen = auf ? "" : modelData.pfad; }
                    Keys.onReturnPressed: druecke()
                    Keys.onSpacePressed: druecke()
                    MouseArea { id: zeiger; anchors.fill: parent; hoverEnabled: true; onClicked: kachel.druecke() }
                    Rectangle {
                        x: 14; y: 14; width: 44; height: 44; radius: 22
                        color: kachel.modelData.verbunden ? Thema.akzent : Qt.alpha(Thema.text, .1)
                        Bild { anchors.centerIn: parent; width: 24; height: 24; zeichen: kachel.modelData.zeichen; farbe: kachel.modelData.verbunden ? Thema.akzenttext : Thema.text }
                    }
                    Row {
                        visible: kachel.modelData.akku >= 0
                        anchors { right: parent.right; rightMargin: 12; top: parent.top; topMargin: 16 }
                        spacing: 6
                        Bild { width: 18; height: 18; zeichen: "akku"; anchors.verticalCenter: parent.verticalCenter }
                        Schrift { text: kachel.modelData.akku + " %"; font.pixelSize: 13 }
                    }
                    Schrift { x: 14; y: 68; width: parent.width - 28; text: kachel.modelData.name; elide: Text.ElideRight; font.weight: Font.DemiBold }
                    Schrift { x: 14; y: 90; width: parent.width - 28; elide: Text.ElideRight; font.pixelSize: 13; color: Thema.neben; text: kachel.modelData.laeuft || kachel.modelData.meldung || (kachel.modelData.verbunden ? "Verbunden" : kachel.modelData.art) }
                }
            }
        }
        Karte {
            visible: seite.gewaehlt !== null
            width: parent.width
            titel: seite.gewaehlt ? seite.gewaehlt.name : ""
            readonly property var g: seite.gewaehlt || { name: "", pfad: "", auto: false, meldung: "" }
            id: mehr
            Item {
                width: parent.width
                height: tun.implicitHeight + 24
                Flow {
                    id: tun
                    anchors { left: parent.left; right: parent.right; margins: 16; verticalCenter: parent.verticalCenter }
                    spacing: 8
                    Knopf { text: mehr.g.verbunden ? "Trennen" : "Verbinden"; betont: !mehr.g.verbunden; enabled: !mehr.g.laeuft; onClicked: mehr.g.verbunden ? Funk.trenne(mehr.g.pfad) : Funk.verbinde(mehr.g.pfad) }
                    Knopf { visible: mehr.g.senden === true; text: "Datei senden …"; onClicked: Funk.sendeDatei(mehr.g.pfad) }
                    Knopf { visible: !seite.vergessen; text: "Vergessen"; bild: "muell"; onClicked: seite.vergessen = true }
                    Schrift { visible: seite.vergessen; height: 34; verticalAlignment: Text.AlignVCenter; text: "Wirklich? Danach musst du es neu koppeln." }
                    Knopf { visible: seite.vergessen; text: "Ja, vergessen"; betont: true; onClicked: { Funk.vergiss(mehr.g.pfad); seite.offen = ""; } }
                    Knopf { visible: seite.vergessen; text: "Nein"; onClicked: seite.vergessen = false }
                    Schrift { visible: text !== ""; width: tun.width; wrapMode: Text.WordWrap; text: mehr.g.meldung || "" }
                }
            }
            Stellzeile { width: parent.width; strich: true; z_: ({ name: "Name", art: "text" }); wert: mehr.g.name; onGeaendert: neu => Funk.umbenennen(mehr.g.pfad, neu) }
            Stellzeile { width: parent.width; strich: true; z_: ({ name: "Von selbst verbinden", hilfe: "Sobald das Gerät an ist.", art: "schalter" }); wert: mehr.g.auto; onGeaendert: neu => Funk.auto(mehr.g.pfad, neu) }
        }
    }

    // ---- In der Nähe
    Karte {
        visible: seite.stand.an
        width: parent.width
        titel: "In der Nähe"
        Repeater {
            model: seite.fremde
            Zeile {
                id: fremd
                required property var model
                readonly property var modelData: model.g
                width: parent.width
                height: 54
                leftPadding: 16
                rightPadding: 12
                text: modelData.name
                enabled: !modelData.laeuft
                onClicked: Funk.verbinde(modelData.pfad)
                contentItem: RowLayout {
                    spacing: 12
                    Bild { Layout.preferredWidth: 22; Layout.preferredHeight: 22; zeichen: fremd.modelData.zeichen }
                    ColumnLayout {
                        spacing: 1
                        Schrift { Layout.fillWidth: true; text: fremd.modelData.name; elide: Text.ElideRight }
                        Schrift { Layout.fillWidth: true; text: fremd.modelData.laeuft || fremd.modelData.meldung || fremd.modelData.art; font.pixelSize: 13; color: Thema.neben; elide: Text.ElideRight }
                    }
                    // Je mehr Striche, desto näher
                    Row {
                        spacing: 4
                        Repeater {
                            model: 4
                            Rectangle { required property int index; anchors.bottom: parent.bottom; width: 4; height: 5 + index * 4; radius: 2; color: Qt.alpha(Thema.text, fremd.modelData.nah > -90 + index * 13 ? .85 : .2) }
                        }
                    }
                    Schrift { visible: !fremd.modelData.laeuft; text: "Koppeln"; color: Thema.neben }
                }
            }
        }
        Schrift { visible: seite.fremde.count === 0; width: parent.width; padding: 16; wrapMode: Text.WordWrap; color: Thema.neben; text: "Noch nichts gefunden. Schalte dein Gerät in den Koppelmodus: bei Kopfhörern meist die Einschalttaste lange halten, bis ein Licht blinkt." }
    }
    Karte {
        visible: seite.stand.an
        width: parent.width
        titel: "Dieser Rechner"
        Stellzeile { width: parent.width; z_: ({ name: "Name", hilfe: "So sehen ihn andere Geräte.", art: "text", bild: "laptop" }); wert: seite.stand.name; onGeaendert: neu => Funk.nenne(neu) }
        Stellzeile { width: parent.width; strich: true; z_: ({ name: "Für andere sichtbar", hilfe: "Nur nötig, wenn das andere Gerät diesen Rechner suchen soll. Geht nach kurzer Zeit von selbst wieder aus.", art: "schalter" }); wert: seite.stand.sichtbar; onGeaendert: neu => Funk.sichtbar(neu) }
    }
}
