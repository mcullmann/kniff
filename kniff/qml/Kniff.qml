import QtQuick
import QtQuick.Window
import QtQml

// Alle Fenster der Oberfläche. Python richtet sie anhand ihres objectName ein (shell.py).
QtObject {
    id: alles
    readonly property var lage: K.lage

    readonly property Window grund: Schreibtisch { objectName: "grund" }
    readonly property Window leiste: Window {
        objectName: "leiste"
        title: "Kniff-Leiste"
        flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
        color: "transparent"
        Item {
            anchors.fill: parent
            HoverHandler { id: drauf }      // außerhalb der Leiste, weil sie sich verstecken und dabei wegfahren kann
            Leiste { anchors.fill: parent; lage: alles.lage; vorschau: alles.vorschau; drauf: drauf.hovered }
        }
    }
    readonly property Window vorschau: Vorschau { objectName: "vorschau"; lage: alles.lage }
    readonly property Window klappe: Klappe { objectName: "klappe"; lage: alles.lage }
    readonly property Window start: Startmenue { objectName: "start"; lage: alles.lage }
    readonly property Window menue: Menue { objectName: "menue"; lage: alles.lage }
    readonly property Window hilfe: Tastenhilfe { objectName: "hilfe"; lage: alles.lage }
    readonly property Window meldungen: Meldungen { objectName: "meldungen"; lage: alles.lage }
    readonly property Window einblendung: Einblendung { objectName: "einblendung"; lage: alles.lage }
    readonly property Window kante: Window {
        objectName: "kante"
        flags: Qt.FramelessWindowHint | Qt.BypassWindowManagerHint | Qt.WindowTransparentForInput
        color: "transparent"
        Rectangle {
            anchors.fill: parent
            anchors.margins: 6
            radius: 12
            color: Qt.alpha(Thema.akzent, .28)
            border.width: 2
            border.color: Thema.akzent
        }
    }
    readonly property Window aufnahme: Aufnahme { objectName: "aufnahme"; lage: alles.lage }
    readonly property Window fensterwahl: Fensterwahl { objectName: "fensterwahl" }
    readonly property Window einstellungen: Einstellungen { objectName: "einstellungen" }
    readonly property Instantiator nummern: Instantiator { model: Schirme.liste.filter(s => s.an && !s.gleich); delegate: Schirmnummern {} }
    readonly property Window mikrofon: Mikrofon { objectName: "mikrofon"; lage: alles.lage }
    readonly property Window filmzeichen: Filmzeichen { objectName: "filmzeichen"; lage: alles.lage }
    readonly property Window filmrahmen: Filmrahmen { objectName: "filmrahmen" }
    readonly property Instantiator stapel: Instantiator {
        model: Ideen.reiter
        delegate: Reiter {
            required property var model
            nummer: model.id
            lage: model.lage
            reiter: model.reiter
        }
    }
    readonly property Connections horcher: Connections {
        target: K
        function onKanteGezeigt(r) {
            if (r) {
                alles.kante.x = r.x; alles.kante.y = r.y; alles.kante.width = r.width; alles.kante.height = r.height;
            }
            alles.kante.visible = !!r;
        }
    }
}
