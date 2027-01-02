import QtQuick
import QtQuick.Layouts
import "../dateien"

// Einrichten in fünf kleinen Schritten. weiter() und zurueck() ruft die Fußzeile des Fensters.
ColumnLayout {
    id: s
    property int schritt: 0
    property bool erstes: true
    property bool alles: true
    property var was: []
    property string wann: "tag"
    property bool offen: false
    readonly property var namen: erstes ? ["wohin", "was", "passwort", "zettel", "wann"] : ["wohin", "passwort", "zettel"]
    readonly property string jetzt: namen[schritt]
    readonly property bool letzter: schritt === namen.length - 1 || offen && jetzt === "passwort" && !erstes
    readonly property bool kann: jetzt === "wohin" ? !!ort.ziel && !D.w.beschaeftigt : jetzt === "was" ? alles || was.length > 0 : jetzt === "passwort" ? offen || pw.fertig : jetzt === "zettel" ? zettel.fertig : true
    function beginne() { erstes = D.w.ziele.length === 0; schritt = 0; alles = true; was = []; wann = "tag"; offen = false; ort.leere(); pw.leere(); D.vergissFehler(); }
    function weiter() {
        D.vergissFehler();
        if (letzter) {
            D.richteEin(JSON.stringify(Object.assign({}, ort.ziel, { offen: offen })), offen ? "" : pw.wort, JSON.stringify(erstes ? { was: alles ? [] : was, wann: wann } : null));
            return;
        }
        schritt += jetzt === "passwort" && offen ? 2 : 1;
        if (jetzt === "zettel" && !zettel.gruppen.length) zettel.neu();
        if (jetzt === "was") D.schaetze("[]");
    }
    function zurueck() { D.vergissFehler(); if (!schritt) return false; schritt -= jetzt === "wann" && offen ? 2 : 1; return true; }
    onWasChanged: if (!alles && was.length) D.schaetze(JSON.stringify(was))
    onAllesChanged: if (alles && jetzt === "was") D.schaetze("[]")
    spacing: 12
    Connections { target: D; function onGewaehlt(wofuer, pfad) { if (wofuer === "was" && !s.was.includes(pfad)) s.was = s.was.concat([pfad]); } }

    Row {
        spacing: 6
        Repeater { model: s.namen.length; Rectangle { required property int index; width: index === s.schritt ? 26 : 8; height: 8; radius: 4; color: index <= s.schritt ? F.akzent : Qt.alpha(F.text, .18); Behavior on width { NumberAnimation { duration: F.dauer; easing.type: Easing.InOutQuad } } } }
    }
    Absatz {
        font.pixelSize: 20; font.weight: Font.DemiBold; lineHeight: 1
        text: ({ wohin: "Wohin mit dem Backup?", was: "Was soll mit?", passwort: "Ein Passwort für dein Backup", zettel: "Dein Rettungszettel", wann: "Wann soll Rastona sichern?" })[s.jetzt]
    }

    Ortswahl { id: ort; visible: s.jetzt === "wohin"; Layout.fillWidth: true }

    // ---- Was?
    ColumnLayout {
        visible: s.jetzt === "was"
        spacing: 8
        Wahl { zeichen: "heim"; name: "Alles, was mir gehört (empfohlen)"; hilfe: "Dokumente, Bilder, Einstellungen, E-Mails: dein ganzer persönlicher Ordner"; an: s.alles; onGeklickt: s.alles = true }
        Wahl { zeichen: "ordner"; name: "Nur bestimmte Ordner"; an: !s.alles; onGeklickt: s.alles = false }
        Flow {
            visible: !s.alles
            Layout.fillWidth: true; Layout.leftMargin: 12
            spacing: 12
            Repeater {
                model: D.ordner.concat(s.was.filter(p => !D.ordner.some(o => o.pfad === p)).map(p => ({ pfad: p, name: p })))
                Haken { required property var modelData; text: modelData.name; an: s.was.includes(modelData.pfad); onGeklickt: s.was = an ? s.was.filter(p => p !== modelData.pfad) : s.was.concat([modelData.pfad]) }
            }
            Taster { hoehe: 26; zeichen: "plus"; wort: "Anderer Ordner"; onClicked: D.frageOrdner("was", "Welcher Ordner soll mit?") }
        }
        Absatz { color: F.neben; font.pixelSize: 13; text: D.w.schaetzung ? "Das sind etwa " + D.w.schaetzung + ". Ab dem zweiten Mal kommt nur noch dazu, was sich geändert hat." : "Rastona rechnet aus, wie viel das ist …" }
        Absatz { color: F.neben; font.pixelSize: 13; text: "Nicht dabei: Zwischenspeicher, Papierkorb und heruntergeladene Spiele. Das lässt sich später ändern." }
    }

    // ---- Passwort
    ColumnLayout {
        visible: s.jetzt === "passwort"
        spacing: 12
        Absatz { text: "Geht die Platte verloren, kann damit niemand deine Dateien lesen. Rastona merkt sich das Passwort. Du brauchst es erst auf einem neuen Rechner." }
        Passwort { id: pw; visible: !s.offen; Layout.fillWidth: true }
        Haken { visible: !ort.ziel || ort.ziel.art !== "fern"; text: "Ohne Passwort sichern"; an: s.offen; onGeklickt: s.offen = !s.offen }
        Absatz { visible: s.offen; text: "Dann kann jeder, der die Platte findet, alle deine Dateien lesen."; color: F.dunkel ? "#ffb066" : "#a04a00" }
    }

    Schluessel { id: zettel; visible: s.jetzt === "zettel"; name: ort.ziel ? ort.ziel.name || "Backup" : ""; Layout.fillWidth: true }

    // ---- Wann?
    ColumnLayout {
        visible: s.jetzt === "wann"
        spacing: 8
        Wahl { zeichen: "kalender"; name: "Jeden Tag von selbst (empfohlen)"; hilfe: "Sobald die Platte angesteckt ist. Du merkst davon fast nichts."; an: s.wann === "tag"; onGeklickt: s.wann = "tag" }
        Wahl { zeichen: "uhr"; name: "Jede Woche von selbst"; an: s.wann === "woche"; onGeklickt: s.wann = "woche" }
        Wahl { zeichen: "maus"; name: "Nur wenn ich auf „Jetzt sichern“ klicke"; hilfe: "Rastona erinnert dich nach zwei Wochen."; an: s.wann === "hand"; onGeklickt: s.wann = "hand" }
    }
}
