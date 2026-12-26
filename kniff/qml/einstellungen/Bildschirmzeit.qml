import QtQuick
import QtQuick.Layouts
import ".."

// Bildschirmzeit: oben die eigene Zeit des Kindes, darunter die Regeln für Eltern. Durchgesetzt wird sie vom Dienst (kinderzeit.py).
// Die Datei heißt nicht „Kinder“: Der Name würde das gleichnamige Objekt aus Python verdecken.
Column {
    id: seite
    spacing: 20
    readonly property var eigen: Kinder.eigen
    readonly property bool begrenzt: eigen.name !== undefined
    property bool eltern: false
    readonly property var konten: JSON.parse(Kinder.konten)
    readonly property var tage: ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
    readonly property var minuten: [[-1, "Ohne Grenze"], [0, "Gar nicht"]].concat([15, 30, 45, 60, 75, 90, 105, 120, 150, 180, 210, 240, 300, 360, 480].map(m => [m, dauer(m)]))
    readonly property var zeiten: { const z = []; for (let h = 0; h < 24; h++) for (const m of ["00", "15", "30", "45"]) z.push([String(h).padStart(2, "0") + ":" + m, h + ":" + m + " Uhr"]); return z; }
    function dauer(m) { return m < 60 ? m + " Minuten" : (m === 60 ? "1 Stunde" : Math.floor(m / 60) + (m % 60 || m < 120 ? " Std." : " Stunden")) + (m % 60 ? " " + m % 60 + " Min." : ""); }
    // Steht ein Wert nicht in der Liste (von Hand eingetragen oder je Tag verschieden), kommt er dazu.
    function mit(liste, wert, text) { return liste.some(w => w[0] === wert) ? liste : [[wert, text]].concat(liste); }
    Component.onCompleted: Kinder.lies()

    component Nachlegen: Flow {
        id: legen
        property string name
        property bool zurueck: false
        spacing: 8
        Repeater {
            model: [15, 30, 60]
            Knopf { required property int modelData; enabled: !Kinder.wartet; bild: "plus"; text: seite.dauer(modelData); onClicked: Kinder.mehr(legen.name, modelData) }
        }
        Knopf { visible: legen.zurueck; enabled: !Kinder.wartet; bild: "widerruf"; text: "Nachgelegtes zurücknehmen"; onClicked: Kinder.mehr(legen.name, 0) }
    }

    Karte {
        visible: seite.begrenzt
        width: parent.width
        titel: "Deine Zeit heute"
        rand: 16
        Column {
            width: parent.width
            spacing: 12
            Schrift { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 24; font.weight: Font.DemiBold; text: seite.eigen.rest === null ? "Heute ohne Grenze" : seite.eigen.rest > 0 ? "Noch " + seite.eigen.text : "Die Zeit ist um" }
            Rectangle {
                visible: seite.eigen.minuten > 0
                width: parent.width; height: 8; radius: 4
                color: Qt.alpha(Thema.text, .15)
                Rectangle { height: parent.height; radius: 4; color: Thema.akzent; width: parent.width * Math.min(1, seite.eigen.benutzt / Math.max(1, seite.eigen.minuten * 60 + seite.eigen.dazu)) }
            }
            Schrift { width: parent.width; wrapMode: Text.WordWrap; color: Thema.neben; text: "Heute schon benutzt: " + seite.eigen.benutzttext + "\nDie Uhr läuft, solange du angemeldet bist. Bei „Abmelden“ hält sie an, beim Sperren nicht." }
            Schrift { width: parent.width; wrapMode: Text.WordWrap; text: "Mehr Zeit? Das geht nur mit dem Passwort eines Elternteils:" }
            Nachlegen { width: parent.width; name: seite.eigen.name || "" }
        }
    }
    Knopf { visible: seite.begrenzt; text: "Für Eltern"; bild: seite.eltern ? "hoch" : "runter"; onClicked: seite.eltern = !seite.eltern }
    Schrift { visible: Kinder.meldung !== ""; width: parent.width; wrapMode: Text.WordWrap; color: "#e5534b"; text: Kinder.meldung }

    Repeater {
        model: seite.begrenzt && !seite.eltern ? [] : seite.konten.filter(k => k.geht)
        Karte {
            id: karte
            required property var modelData
            property var regel: modelData.regel
            property bool einzeln: false
            readonly property bool anders: JSON.stringify(regel) !== JSON.stringify(modelData.regel)
            readonly property var stand: Kinder.staende[modelData.name]
            width: seite.width
            titel: modelData.voll
            function gleich(feld, tage) { const w = tage.map(t => JSON.stringify(regel[feld][t])); return w.every(x => x === w[0]); }
            function aendere(feld, tage, wert) { const r = JSON.parse(JSON.stringify(regel)); for (const t of tage) r[feld][t] = wert(r[feld][t]); regel = r; }

            component Zeitzeile: Stellzeile {
                property var gilt
                readonly property var w: karte.regel.minuten[gilt[0]]
                readonly property bool eins: karte.gleich("minuten", gilt)
                width: karte.width
                strich: true
                wert: !eins ? "?" : w === null ? -1 : w
                property string name
                z_: ({ name: name, art: "wahl", werte: seite.mit(seite.minuten, wert, eins ? seite.dauer(w || 0) : "Je Tag verschieden") })
                onGeaendert: neu => { if (neu !== "?") karte.aendere("minuten", gilt, () => neu < 0 ? null : neu); }
            }
            component Bettzeile: Column {
                id: bett
                property var gilt
                property string name
                readonly property var w: karte.regel.schlaf[gilt[0]]
                readonly property bool eins: karte.gleich("schlaf", gilt)
                width: karte.width
                Stellzeile {
                    width: parent.width
                    strich: true
                    z_: ({ name: bett.name, hilfe: "In dieser Zeit bleibt der Rechner zu.", art: "wahl", werte: seite.mit([["", "Keine Schlafenszeit"]].concat(seite.zeiten.map(z => [z[0], "Ab " + z[1]])), wert, bett.eins ? "Ab " + wert + " Uhr" : "Je Tag verschieden") })
                    wert: !bett.eins ? "?" : bett.w ? bett.w[0] : ""
                    onGeaendert: neu => { if (neu !== "?") karte.aendere("schlaf", bett.gilt, alt => neu ? [neu, alt && alt[1] !== neu ? alt[1] : neu === "07:00" ? "08:00" : "07:00"] : null); }
                }
                Stellzeile {
                    width: parent.width
                    visible: bett.eins && !!bett.w
                    z_: ({ name: "Morgens wieder ab", art: "wahl", werte: seite.mit(seite.zeiten.filter(z => !bett.w || z[0] !== bett.w[0]), wert, wert + " Uhr") })
                    wert: bett.w ? bett.w[1] : ""
                    onGeaendert: neu => karte.aendere("schlaf", bett.gilt, alt => [alt[0], neu])
                }
            }

            Stellzeile {
                width: parent.width
                z_: ({ name: "Bildschirmzeit begrenzen", art: "schalter", bild: "person", hilfe: !karte.modelData.regel.an ? "Gilt in jeder Oberfläche, nicht nur in Kniff."
                    : !karte.stand ? "Der Dienst läuft gerade nicht, deshalb gilt keine Grenze." : (karte.stand.da ? "Gerade angemeldet. " : "") + "Heute benutzt: " + karte.stand.benutzttext + (karte.stand.rest === null ? ", ohne Grenze" : ", übrig: " + karte.stand.text) })
                wert: karte.regel.an
                onGeaendert: neu => { const r = JSON.parse(JSON.stringify(karte.regel)); r.an = neu; karte.regel = r; }
            }
            Column {
                visible: karte.regel.an && !karte.einzeln
                Zeitzeile { name: "Zeit an Schultagen (Montag bis Freitag)"; gilt: [0, 1, 2, 3, 4] }
                Zeitzeile { name: "Zeit am Wochenende"; gilt: [5, 6] }
                Bettzeile { name: "Schlafenszeit vor Schultagen"; gilt: [6, 0, 1, 2, 3] }
                Bettzeile { name: "Schlafenszeit am Freitag und Samstag"; gilt: [4, 5] }
            }
            Loader {
                active: karte.regel.an && karte.einzeln
                visible: active
                sourceComponent: Column {
                    Repeater {
                        model: 7
                        Column {
                            required property int index
                            Zeitzeile { name: seite.tage[index] + ": Zeit"; gilt: [index] }
                            Bettzeile { name: seite.tage[index] + "abend: Schlafenszeit"; gilt: [index] }
                        }
                    }
                }
            }
            Item {
                visible: karte.modelData.regel.an && !!karte.stand && !karte.anders
                width: parent.width; height: visible ? heute.height + 28 : 0
                Column {
                    id: heute
                    x: 16; y: 14; width: parent.width - 32
                    spacing: 8
                    Schrift { text: karte.stand && karte.stand.dazu > 0 ? "Heute Zeit nachlegen (schon dabei: " + Math.round(karte.stand.dazu / 60) + " Min.)" : "Heute Zeit nachlegen" }
                    Nachlegen { width: parent.width; name: karte.modelData.name; zurueck: !!karte.stand && (karte.stand.dazu > 0 || karte.stand.frei) }
                }
            }
            Item {
                visible: karte.regel.an || karte.anders
                width: parent.width; height: visible ? 58 : 0
                RowLayout {
                    anchors { fill: parent; leftMargin: 12; rightMargin: 14 }
                    spacing: 8
                    Knopf { visible: karte.regel.an; text: karte.einzeln ? "Einfache Ansicht" : "Jeden Tag einzeln"; onClicked: karte.einzeln = !karte.einzeln }
                    Item { Layout.fillWidth: true }
                    Knopf { visible: karte.anders; text: "Verwerfen"; onClicked: karte.regel = karte.modelData.regel }
                    Knopf { visible: karte.anders; enabled: !Kinder.wartet; betont: true; bild: "haken"; text: "Übernehmen"; onClicked: Kinder.setze(JSON.stringify({ [karte.modelData.name]: karte.regel })) }
                }
            }
        }
    }

    Karte {
        id: ohne
        readonly property var wer: seite.konten.filter(k => !k.geht)
        visible: !seite.begrenzt || seite.eltern
        width: parent.width
        titel: "Kinder und Eltern"
        Repeater {
            model: ohne.wer
            Stellzeile {
                required property var modelData
                required property int index
                width: ohne.width
                strich: index > 0
                z_: ({ name: modelData.voll, bild: "schild", art: "info", hilfe: "Darf den Rechner verwalten. Dafür gibt es keine Grenze, damit sich niemand aussperrt." })
                wert: modelData.du ? "Du" : ""
            }
        }
        Stellzeile {
            width: parent.width
            strich: ohne.wer.length > 0
            z_: ({ name: "Kind hinzufügen", bild: "plus", art: "knopf", hilfe: "Lege ein eigenes Konto an und wähle die Kontoart „Standard“, nicht „Verwalter“. Danach steht das Kind hier." })
            wert: "Konto anlegen …"
            onGeaendert: Kinder.anlegen()
        }
    }
    Karte {
        visible: !seite.begrenzt || seite.eltern
        width: parent.width
        titel: "Wie sicher ist das?"
        rand: 16
        Schrift {
            width: parent.width
            wrapMode: Text.WordWrap
            text: "Die Grenze gilt für das Konto des Kindes in jeder Oberfläche. Eine andere Sitzung wie Cinnamon hilft also nicht.\n\nUmgehen lässt sie sich mit einem anderen Konto, dessen Passwort das Kind kennt, mit einem Linux auf einem USB-Stick, über den Rettungsmodus beim Start oder mit einer verstellten Uhr im BIOS. Dagegen helfen ein geheimes Passwort und ein BIOS-Passwort.\n\nTippe dein Passwort nur ein, wenn du sicher bist, dass kein fremdes Programm mitliest. Am sichersten legst du Zeit in deinem eigenen Konto nach."
        }
    }
}
