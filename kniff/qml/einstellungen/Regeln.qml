import QtQuick
import QtQuick.Layouts
import ".."

// Fensterregeln: Wo und wie die Fenster eines Programms aufgehen.
Column {
    id: seite
    spacing: 20
    property int offen: -1
    readonly property var w: Werk.regelwahl
    readonly property var programme: { K.fensterzahl; Werk.regeln; return Werk.offeneProgramme(); }
    Karte {
        width: parent.width
        titel: "Neue Regel"
        Stellzeile {
            width: parent.width
            z_: ({ name: "Für welches Programm?", hilfe: "Zu sehen sind die Programme, die gerade offen sind.", art: "wahl", werte: seite.programme, bild: "plus" })
            wert: ""
            onGeaendert: neu => { if (neu) { Werk.neueRegel(neu); seite.offen = Werk.regeln.length - 1; } gezeigt = ""; }
        }
    }
    Schrift { width: parent.width; visible: Werk.regeln.length === 0; color: Thema.neben; wrapMode: Text.WordWrap; text: "Noch keine Regel. Ein Beispiel: Musik öffnet sich immer auf Arbeitsfläche 3 und bleibt im Vordergrund." }
    Repeater {
        model: Werk.regeln.length
        Karte {
            id: karte
            required property int index
            readonly property var r: Werk.regeln[index] || ({ klasse: "", titel: "" })
            readonly property bool auf: seite.offen === index
            width: seite.width
            function setze(feld, wert) { Werk.setzeRegel(index, feld, wert); }
            readonly property string kurz: {
                const a = [];
                const nenne = (liste, wert) => (liste.find(x => x[0] === wert) || ["", ""])[1];
                if (r.lage) a.push(nenne(seite.w.lage, r.lage));
                if (r.flaeche) a.push("Arbeitsfläche " + r.flaeche);
                if (r.schirm) a.push(nenne(seite.w.schirm, r.schirm));
                if (r.ebene) a.push(nenne(seite.w.ebene, r.ebene));
                if (r.rahmen === false) a.push("ohne Rahmen");
                if (r.leiste === false) a.push("nicht in der Leiste");
                if (r.fokus === false) a.push("drängt sich nicht vor");
                if (r.deckkraft < 100) a.push("Deckkraft " + r.deckkraft + " %");
                return a.join(", ") || "Noch nichts eingestellt";
            }
            Item {
                width: parent.width; height: 58
                RowLayout {
                    anchors { fill: parent; leftMargin: 16; rightMargin: 10 }
                    spacing: 10
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Schrift { Layout.fillWidth: true; text: (karte.r.klasse || "Jedes Programm") + (karte.r.titel ? " · " + karte.r.titel : ""); textFormat: Text.PlainText; font.weight: Font.DemiBold; elide: Text.ElideRight }
                        Schrift { Layout.fillWidth: true; text: karte.kurz; color: Thema.neben; font.pixelSize: 12; elide: Text.ElideRight }
                    }
                    Bildknopf {
                        bild: karte.auf ? "hoch" : "stift"
                        groesse: 16
                        text: karte.auf ? "Zuklappen" : "Bearbeiten"
                        onClicked: seite.offen = karte.auf ? -1 : karte.index
                    }
                    Bildknopf { bild: "muell"; groesse: 16; text: "Regel löschen"; onClicked: { seite.offen = -1; Werk.wegRegel(karte.index); } }
                }
            }
            Column {
                width: parent.width
                visible: karte.auf
                height: visible ? implicitHeight : 0
                component Feld: Stellzeile { width: parent.width; strich: true }
                Feld { z_: ({ name: "Fensterklasse", hilfe: "So nennt sich das Programm selbst. * steht für beliebig viele Zeichen.", art: "text" }); wert: karte.r.klasse; onGeaendert: neu => karte.setze("klasse", neu.trim()) }
                Feld { z_: ({ name: "Nur mit diesem Titel", hilfe: "Leer heißt: jeder Titel. Zum Beispiel: *YouTube*", art: "text" }); wert: karte.r.titel; onGeaendert: neu => karte.setze("titel", neu.trim()) }
                Feld { z_: ({ name: "Platz", art: "wahl", werte: seite.w.lage }); wert: karte.r.lage; onGeaendert: neu => karte.setze("lage", neu) }
                Feld { z_: ({ name: "Arbeitsfläche", art: "wahl", werte: [[0, "Wie immer"]].concat([...Array(R.werte["fenster.flaechen"]).keys()].map(i => [i + 1, "Arbeitsfläche " + (i + 1)])) }); wert: karte.r.flaeche; onGeaendert: neu => karte.setze("flaeche", neu) }
                Feld { z_: ({ name: "Bildschirm", art: "wahl", werte: seite.w.schirm }); wert: karte.r.schirm; onGeaendert: neu => karte.setze("schirm", neu) }
                Feld { z_: ({ name: "Vorn oder hinten", art: "wahl", werte: seite.w.ebene }); wert: karte.r.ebene; onGeaendert: neu => karte.setze("ebene", neu) }
                Feld { z_: ({ name: "Deckkraft", hilfe: "Wirkt sofort, auch bei offenen Fenstern.", art: "regler", von: 20, bis: 100, schritt: 5, einheit: "%" }); wert: karte.r.deckkraft; onGeaendert: neu => karte.setze("deckkraft", neu) }
                Feld { z_: ({ name: "Titelleiste und Rahmen", art: "schalter" }); wert: karte.r.rahmen; onGeaendert: neu => karte.setze("rahmen", neu) }
                Feld { z_: ({ name: "In der Leiste zeigen", art: "schalter" }); wert: karte.r.leiste; onGeaendert: neu => karte.setze("leiste", neu) }
                Feld { z_: ({ name: "Wird beim Öffnen aktiv", art: "schalter" }); wert: karte.r.fokus; onGeaendert: neu => karte.setze("fokus", neu) }
            }
        }
    }
    Schrift { width: parent.width; visible: Werk.regeln.length > 0; color: Thema.neben; font.pixelSize: 12; wrapMode: Text.WordWrap; text: "Regeln gelten für Fenster, die sich ab jetzt öffnen." }
}
