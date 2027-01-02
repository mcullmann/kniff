import QtQuick
import QtQuick.Layouts

// „Für Experten“ in den Einstellungen eines Widgets. Welche Felder es gibt, steht in daten/widgets.json.
ColumnLayout {
    id: feld
    required property var karte
    readonly property bool offen: Widgets.allgemein.bastler
    readonly property string ort: !karte.o.immer ? "" : karte.o.ebene !== "platz" ? karte.o.ebene : karte.o.oben ? "oben" : karte.o.ecke[0] === "l" ? "links" : "rechts"
    spacing: 8
    Umschalter { text: "Auf dem Schreibtisch zeigen"; checked: feld.karte.o.immer; onToggled: Widgets.docke(feld.karte.kennung, checked ? "tisch" : "") }
    Auswahl {
        visible: feld.karte.o.immer
        Layout.fillWidth: true
        readonly property var orte: [["tisch", "Hinter den Fenstern"], ["vorn", "Immer im Vordergrund"], ["links", "Am linken Rand, Fenster daneben"], ["rechts", "Am rechten Rand, Fenster daneben"], ["oben", "Am oberen Rand, Fenster darunter"]]
        Accessible.name: "Wo es liegt"
        model: orte.map(o => o[1])
        currentIndex: orte.findIndex(o => o[0] === feld.ort)
        onActivated: i => Widgets.docke(feld.karte.kennung, orte[i][0])
    }
    Auswahl {
        visible: feld.karte.o.immer && Widgets.schirme.length > 0
        Layout.fillWidth: true
        Accessible.name: "Auf welchem Bildschirm"
        model: Widgets.schirme.map(s => s.text)
        currentIndex: { feld.karte.o.schirm; return Widgets.schirme.findIndex(s => s.name === Widgets.schirmVon(feld.karte.kennung)); }
        onActivated: i => Widgets.aufSchirm(feld.karte.kennung, Widgets.schirme[i].name)
    }
    Schrift { visible: feld.karte.o.immer; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Oder zieh das Widget mit der Maus nach links, rechts oder oben an den Bildschirmrand. Fenster machen ihm dann Platz." }
    Knopf { text: "Widget löschen"; padding: 6; bild: "muell"; onClicked: Widgets.weg(feld.karte.kennung) }
    Knopf { text: "Für Experten"; padding: 6; bild: feld.offen ? "hoch" : "runter"; onClicked: Widgets.allgemeinSetzen("bastler", !feld.offen) }
    Loader {
        Layout.fillWidth: true
        active: feld.offen
        visible: active
        sourceComponent: ColumnLayout {
            spacing: 8
            Feld { m: ({ id: "name", name: "Eigener Name", art: "text", platz: feld.karte.info.name }) }
            Schrift { text: "Farbe"; font.pixelSize: 13 }
            RowLayout {
                spacing: 6
                Repeater {
                    model: [""].concat(Widgets.farben)
                    Rectangle {
                        required property string modelData
                        readonly property bool gewaehlt: feld.karte.o.farbe === modelData
                        implicitWidth: 24; implicitHeight: 24; radius: Thema.karte
                        color: modelData || Qt.alpha(Thema.text, .1)
                        border.width: gewaehlt || activeFocus ? 3 : 1
                        border.color: activeFocus ? Thema.akzent : Qt.alpha(Thema.text, gewaehlt ? 1 : .35)
                        activeFocusOnTab: true
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: modelData ? "Farbe " + modelData : "Keine Farbe"
                        Accessible.onPressAction: feld.karte.setze("farbe", modelData)
                        Keys.onSpacePressed: feld.karte.setze("farbe", modelData)
                        TapHandler { onTapped: feld.karte.setze("farbe", parent.modelData) }
                    }
                }
            }
            Feld { visible: feld.karte.o.immer; m: ({ id: "zoom", name: "Vergrößern", art: "regler", von: 50, bis: 300, schritt: 5, einheit: "%", hilfe: "Gilt auf dem Schreibtisch." }) }
            Feld { visible: feld.karte.o.immer; m: ({ id: "deckkraft", name: "Deckkraft", art: "regler", von: 0, bis: 100, schritt: 1, einheit: "%" }) }
            Repeater {
                model: feld.karte.info.mehr
                Feld { required property var modelData; m: modelData }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 6
                Knopf { text: "Verdoppeln"; padding: 6; onClicked: Widgets.verdopple(feld.karte.kennung) }
                Knopf { text: "Zurücksetzen"; padding: 6; bild: "widerruf"; onClicked: { Widgets.zuruecksetzen(feld.karte.kennung); feld.karte.einstellen = false; } }
            }
        }
    }

    component Feld: ColumnLayout {
        id: zeile
        required property var m
        readonly property var wert: feld.karte.o[m.id]
        function setze(w) { feld.karte.setze(m.id, w); }
        Layout.fillWidth: true
        spacing: 2
        Umschalter { visible: zeile.m.art === "schalter"; text: zeile.m.name; checked: zeile.wert === true; onToggled: zeile.setze(checked) }
        RowLayout {
            visible: zeile.m.art !== "schalter"
            Schrift { Layout.fillWidth: true; text: zeile.m.name; font.pixelSize: 13; wrapMode: Text.Wrap }
            Schrift { visible: zeile.m.art === "regler"; text: zeile.wert + " " + (zeile.m.einheit || ""); font.pixelSize: 13; color: Thema.neben }
        }
        Loader {
            Layout.fillWidth: true
            visible: active
            active: zeile.m.art !== "schalter"
            sourceComponent: ({ wahl: wahl, regler: regler, text: textfeld })[zeile.m.art] || null
        }
        Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: zeile.m.hilfe || "" }
        Component {
            id: wahl
            Auswahl {
                readonly property var paare: Object.entries(zeile.m.werte).map(([k, v]) => ({ kennung: k, text: v }))
                Accessible.name: zeile.m.name
                model: paare
                textRole: "text"
                currentIndex: paare.findIndex(p => p.kennung === String(zeile.wert))
                onActivated: i => zeile.setze(zeile.m.zahl ? Number(paare[i].kennung) : paare[i].kennung)
            }
        }
        Component {
            id: regler
            Schieber {
                id: schieber
                from: zeile.m.von; to: zeile.m.bis; stepSize: zeile.m.schritt
                Accessible.name: zeile.m.name
                onMoved: zeile.setze(Math.round(value))
                Binding on value { when: !schieber.pressed; value: Number(zeile.wert); restoreMode: Binding.RestoreNone }
            }
        }
        Component {
            id: textfeld
            Eingabe { placeholderText: zeile.m.platz || ""; Accessible.name: zeile.m.name; Component.onCompleted: text = zeile.wert; onEditingFinished: zeile.setze(text.trim()) }
        }
    }
}
