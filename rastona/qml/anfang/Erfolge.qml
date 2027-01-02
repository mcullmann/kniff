import QtQuick
import QtQuick.Layouts
import ".."

// Was ich schon geschafft habe: Stufen, Urkunden, Abzeichen. Was noch fehlt, sagt, wie man es bekommt.
Rollfeld {
    id: feld
    property var daten: ({ kurse: [] })
    property var lohn: ({ stufen: [], abzeichen: [] })
    property var b: ({ abzeichen: [], urkunden: [], kurse: {} })
    signal urkunde(string kurs)
    Column {
        width: feld.width - 12
        spacing: 16
        Satz { width: parent.width; px: 27; font.weight: Font.Bold; text: "Das hast du schon geschafft" }

        // Stufen als Leiter
        Flaeche {
            width: parent.width
            height: stufen.height + 34
            Row {
                id: stufen
                x: 14; y: 17
                width: parent.width - 28
                Repeater {
                    model: feld.lohn.stufen
                    Column {
                        id: stufe
                        required property var modelData
                        required property int index
                        readonly property bool da: index <= feld.b.stufe
                        width: stufen.width / Math.max(1, feld.lohn.stufen.length)
                        spacing: 6
                        Accessible.role: Accessible.StaticText
                        Accessible.name: "Stufe " + modelData.name + (da ? ", erreicht" : "")
                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: stufe.index === feld.b.stufe ? 72 : 56; height: width; radius: width / 2
                            color: stufe.da ? "#f2b134" : Qt.alpha(Thema.text, .08)
                            border.width: stufe.index === feld.b.stufe ? 4 : 0
                            border.color: Thema.akzent
                            Bild { anchors.centerIn: parent; width: parent.width * .55; height: width; zeichen: stufe.modelData.bild; farbe: stufe.da ? "#3a2600" : Thema.neben }
                        }
                        Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 15; font.weight: stufe.index === feld.b.stufe ? Font.Bold : Font.Normal; color: stufe.da ? Thema.text : Thema.neben; text: stufe.modelData.name }
                    }
                }
            }
        }

        // Urkunden
        Repeater {
            model: feld.daten.kurse
            Flaeche {
                id: blatt
                required property var modelData
                readonly property bool da: feld.b.urkunden.includes(modelData.id)
                readonly property var s: feld.b.kurse[modelData.id] || ({ fertig: 0, kapitel: 1 })
                width: parent.width
                height: zeile.implicitHeight + 28
                RowLayout {
                    id: zeile
                    x: 18; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 36
                    spacing: 16
                    Bild { Layout.preferredWidth: 44; Layout.preferredHeight: 44; zeichen: blatt.da ? "fahne" : "schloss"; farbe: blatt.da ? "#f2b134" : Thema.neben }
                    Column {
                        Layout.fillWidth: true
                        spacing: 6
                        Satz { width: parent.width; px: 20; font.weight: Font.Bold; text: blatt.modelData.urkunde }
                        Satz { width: parent.width; px: 16; color: Thema.neben; text: blatt.da ? "Alle Kapitel gelesen und alle Übungen gelöst. Das ist deine Urkunde!" : blatt.s.fertig + " von " + blatt.s.kapitel + " Kapiteln gelesen. Lies alle und löse jede Übung, dann bekommst du eine Urkunde." }
                        Balken { visible: !blatt.da; width: parent.width; teil: blatt.s.fertig / Math.max(1, blatt.s.kapitel) }
                    }
                    Taster { visible: blatt.da; betont: true; text: "Urkunde ansehen"; onClicked: feld.urkunde(blatt.modelData.id) }
                }
            }
        }

        Satz { width: parent.width; px: 22; font.weight: Font.Bold; text: feld.b.abzeichen.length + " von " + feld.lohn.abzeichen.length + " Abzeichen" }
        Grid {
            id: gitter
            width: parent.width
            columns: Math.max(1, Math.floor(width / (Anfang.gross ? 360 : 290)))
            spacing: 12
            Repeater {
                model: feld.lohn.abzeichen
                Abzeichen {
                    required property var modelData
                    a: modelData
                    da: feld.b.abzeichen.includes(modelData.id)
                    width: (gitter.width - (gitter.columns - 1) * 12) / gitter.columns
                    height: Anfang.gross ? 122 : 100
                }
            }
        }
        Item { width: 1; height: 4 }
    }
}
