import QtQuick
import QtQuick.Layouts
import ".."

// Setups im Einzelnen: was dazugehört, was sich beim Öffnen sonst noch ändert.
Column {
    id: seite
    property bool alles: false
    property string offen: ""
    spacing: 20
    readonly property var liste: JSON.parse(Setups.liste)
    readonly property var moeglich: JSON.parse(Setups.moeglich)
    Item {
        width: parent.width
        height: Math.max(erklaerung.height, neu.height)
        Schrift { id: erklaerung; width: parent.width - neu.width - 16; color: Thema.neben; wrapMode: Text.WordWrap; text: seite.liste.length ? "Ein Setup öffnet mit einem Klick alles, was du zusammen brauchst. Klick auf den Stift, um zu ändern, was dazugehört." : "Noch kein Setup. Leg deine Fenster so hin, wie du sie magst, und klick auf „Setup merken“." }
        Knopf { id: neu; anchors.right: parent.right; bild: "plus"; betont: seite.liste.length === 0; text: "Setup merken"; onClicked: K.tue("setups") }
    }
    Repeater {
        model: seite.liste
        Karte {
            id: karte
            required property var modelData
            readonly property var s: modelData
            readonly property bool auf: seite.offen === s.id
            width: seite.width
            Item {
                width: parent.width; height: 76
                RowLayout {
                    anchors { fill: parent; leftMargin: 14; rightMargin: 10 }
                    spacing: 12
                    SetupBild { Layout.preferredWidth: 90; Layout.preferredHeight: 52; setup: karte.s }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Schrift { Layout.fillWidth: true; text: karte.s.name; textFormat: Text.PlainText; font.weight: Font.DemiBold; elide: Text.ElideRight }
                        Schrift { Layout.fillWidth: true; text: karte.s.text + (karte.s.zeit ? ", Stand vom " + karte.s.zeit : ""); color: Thema.neben; font.pixelSize: 12; elide: Text.ElideRight }
                    }
                    Knopf { text: "Öffnen"; Accessible.name: "Setup " + karte.s.name + " öffnen"; onClicked: Setups.stelleHer(karte.s.id) }
                    Bildknopf { bild: karte.auf ? "hoch" : "stift"; groesse: 16; text: karte.auf ? "Zuklappen" : "Bearbeiten"; onClicked: seite.offen = karte.auf ? "" : karte.s.id }
                }
            }
            Loader {
                width: parent.width
                active: karte.auf
                visible: active
                sourceComponent: Column {
                    width: karte.width
                    component Feld: Stellzeile { width: parent.width; strich: true }
                    component Titel: Schrift { width: parent.width; leftPadding: 16; topPadding: 14; bottomPadding: 4; font.weight: Font.DemiBold; color: Thema.neben; font.pixelSize: 13 }
                    Feld { z_: ({ name: "Name", art: "text", bild: "stift" }); wert: karte.s.name; onGeaendert: neu => Setups.benenne(karte.s.id, neu) }
                    Feld {
                        z_: ({ name: "Stand von jetzt übernehmen", hilfe: "Merkt sich die Fenster neu, so wie sie gerade liegen. Der alte Stand bleibt aufgehoben.", art: "", bild: "haken",
                               knoepfe: [{ id: "neu", bild: "haken", name: "Übernehmen", frage: "„" + karte.s.name + "“ durch den Stand von jetzt ersetzen?" }].concat(karte.s.vorher ? [{ id: "alt", bild: "widerruf", name: "Vorigen Stand zurückholen" }] : []) })
                        wert: ""
                        onKnopf: k => k === "neu" ? Setups.uebernimm(karte.s.id) : Setups.alterStand(karte.s.id)
                    }
                    Feld { z_: ({ name: "In der Leiste zeigen", art: "schalter", bild: "nadel" }); wert: karte.s.fest; onGeaendert: neu => Setups.hefteAn(karte.s.id, neu) }
                    Titel { text: "Das gehört dazu" }
                    Repeater {
                        model: karte.s.fenster
                        Column {
                            id: eintrag
                            required property var modelData
                            width: karte.width
                            Feld {
                                z_: ({ name: eintrag.modelData.name, hilfe: [eintrag.modelData.text, eintrag.modelData.wo < 0 ? "auf allen Arbeitsflächen" : karte.s.flaechen.length > 1 ? "Arbeitsfläche " + (eintrag.modelData.wo + 1) : "", eintrag.modelData.klein ? "liegt in der Leiste" : ""].filter(t => t).join(" · "),
                                       symbol: eintrag.modelData.bild, art: "", knoepfe: karte.s.fenster.length > 1 ? [{ id: "weg", bild: "zu", name: "Aus dem Setup nehmen" }] : [] })
                                wert: ""
                                onKnopf: Setups.ohneFenster(karte.s.id, eintrag.modelData.marke)
                            }
                            Feld {
                                visible: eintrag.modelData.browser
                                z_: ({ name: "Webseiten dieses Fensters", hilfe: "Eine oder mehrere Adressen, dazwischen ein Leerzeichen. Leer öffnet ein neues Browserfenster.", art: "text" })
                                wert: eintrag.modelData.adressen.join(" ")
                                onGeaendert: neu => Setups.setzeSeiten(karte.s.id, eintrag.modelData.marke, neu)
                            }
                        }
                    }
                    Titel { text: "Beim Öffnen" }
                    Feld { z_: ({ name: "Was sonst noch offen ist", hilfe: karte.s.andere === "zu" ? "Achtung: Was in diesen Programmen gerade läuft, bricht dabei ab. „Zurück“ öffnet sie nicht wieder." : "", art: "wahl", bild: "fenster", werte: [["klein", "Kommt in die Leiste"], ["lassen", "Bleibt liegen"]].concat(seite.alles || karte.s.andere === "zu" ? [["zu", "Wird geschlossen"]] : []) }); wert: karte.s.andere; onGeaendert: neu => Setups.setze(karte.s.id, "andere", neu) }
                    Feld {
                        visible: karte.s.nur.length === 1 && (seite.alles || karte.s.hier)
                        z_: ({ name: "Auf der Arbeitsfläche öffnen, auf der ich gerade bin", hilfe: "Sonst öffnet es immer Arbeitsfläche " + ((karte.s.nur[0] || 0) + 1) + ".", art: "schalter", bild: "stapel" })
                        wert: karte.s.hier
                        onGeaendert: neu => Setups.setze(karte.s.id, "hier", neu)
                    }
                    Feld {
                        visible: karte.s.netz !== "" || Setups.wlan !== ""
                        z_: ({ name: "Im WLAN „" + (karte.s.netz || Setups.wlan) + "“ anbieten", hilfe: "Kommst du mit diesem WLAN in Verbindung, fragt Rastona, ob es dieses Setup öffnen soll.", art: "schalter", bild: "wlan" })
                        wert: karte.s.netz !== ""
                        onGeaendert: neu => Setups.setze(karte.s.id, "netz", neu ? Setups.wlan : "")
                    }
                    Titel { text: "Das stellt es außerdem um" }
                    Schrift { width: parent.width; leftPadding: 16; rightPadding: 16; bottomPadding: 6; wrapMode: Text.WordWrap; color: Thema.neben; font.pixelSize: 12; text: "Schalte ein, was zu diesem Setup gehört. Rastona merkt es sich so, wie es gerade ist." }
                    Repeater {
                        model: seite.moeglich.filter(d => seite.alles || !d.fein || karte.s.dazu[d.id] !== undefined)
                        Feld {
                            required property var modelData
                            z_: ({ name: modelData.name, hilfe: karte.s.dazu[modelData.id] === undefined ? "" : "Gemerkt: " + karte.s.dazu[modelData.id], art: "schalter", bild: modelData.bild })
                            wert: karte.s.dazu[modelData.id] !== undefined
                            onGeaendert: neu => Setups.setzeDazu(karte.s.id, modelData.id, neu)
                        }
                    }
                    Feld { z_: ({ name: "Dieses Setup löschen", hilfe: "Offene Programme und deine Dateien bleiben, wie sie sind.", art: "", bild: "muell", knoepfe: [{ id: "weg", bild: "muell", name: "Löschen", frage: "„" + karte.s.name + "“ löschen?" }] }); wert: ""; onKnopf: Setups.entferne(karte.s.id) }
                }
            }
        }
    }
}
