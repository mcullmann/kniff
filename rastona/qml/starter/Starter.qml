import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import "../dateien"

// Fragt, bevor ein fremder Starter zum ersten Mal läuft. Der sichere Knopf ist betont und liegt auf der Eingabetaste.
Window {
    id: fenster
    title: "Programm starten?"
    width: 560
    minimumWidth: 460
    minimumHeight: 300
    height: Math.min(Screen.desktopAvailableHeight - 60, inhalt.implicitHeight + fuss.height + 46)
    color: F.rahmen
    visible: true
    onClosing: Qt.quit()
    Shortcut { sequence: "Esc"; onActivated: fenster.close() }

    component Absatz: T { Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 14; lineHeight: 1.15 }
    component Karte: Rectangle {
        default property alias kinder: innen.data
        Layout.fillWidth: true
        implicitHeight: innen.implicitHeight + 28
        radius: F.ecke; color: F.karte; border.color: F.linie
        ColumnLayout { id: innen; x: 16; y: 14; width: parent.width - 32; spacing: 10 }
    }

    Flickable {
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: fuss.top }
        contentHeight: inhalt.implicitHeight + 44
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ColumnLayout {
            id: inhalt
            x: 24; y: 22
            width: parent.width - 48
            spacing: 12
            RowLayout {
                spacing: 12
                Z { zeichen: "schild"; farbe: F.akzentwort; width: 30; height: 30; Layout.alignment: Qt.AlignTop }
                Absatz { text: "Das ist ein Programm, kein Bild und kein Dokument"; font.pixelSize: 20; font.weight: Font.DemiBold; lineHeight: 1 }
            }
            Absatz { text: "Datei: " + D.datei; wrapMode: Text.WrapAnywhere }
            Absatz { visible: D.name !== ""; text: "Sie nennt sich selbst: " + D.name; wrapMode: Text.WrapAnywhere }
            Karte {
                Absatz { font.weight: Font.DemiBold; text: "Kennst du diese Datei?" }
                Absatz { color: F.neben; text: "Ein Programm darf alle deine Dateien lesen und ändern. Kam die Datei mit einer E-Mail oder aus dem Internet, und du hast ein Bild oder einen Brief erwartet? Dann starte sie nicht." }
            }
            Absatz { font.weight: Font.DemiBold; text: "Das wird gestartet:" }
            Karte {
                Absatz { text: D.befehl; font.family: "monospace"; font.pixelSize: 13; wrapMode: Text.WrapAnywhere }
            }
            Absatz { color: F.neben; font.pixelSize: 13; text: "Erlaubst du es, fragt Rastona bei dieser Datei nicht mehr, solange sie gleich bleibt." }
            Absatz { visible: D.fehler !== ""; color: F.akzentwort; text: "Das hat nicht geklappt: " + D.fehler }
        }
    }

    Rectangle {
        id: fuss
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 62; color: F.karte
        Rectangle { width: parent.width; height: 1; color: F.linie }
        RowLayout {
            anchors { fill: parent; leftMargin: 20; rightMargin: 20 }
            spacing: 10
            Item { Layout.fillWidth: true }
            Knopf { text: "Starten"; Accessible.name: text; onClicked: D.starte() }
            Knopf { text: "Nicht starten"; Accessible.name: text; betont: true; focus: true; onClicked: fenster.close() }
        }
    }
}
