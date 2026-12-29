import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Window
import QtQuick.Layouts
import "../dateien"

// Das Fenster „Backup“. Oben drei Reiter, darunter immer nur eine Seite.
Window {
    id: w
    property string seite: "uebersicht"
    property var danach: null
    property alias menue: menue
    readonly property var d: D.w
    title: "Backup"
    width: Math.min(920, D.frei.width - 20)
    minimumWidth: 640; minimumHeight: 480
    color: F.rahmen
    Component.onCompleted: {
        const f = D.frei;
        height = Math.min(690, f.height - 44, Screen.height - 80);
        x = f.x + (f.width - width) / 2; y = f.y + 34 + Math.max(0, (f.height - 34 - height) / 2 - 10);
        show();
    }
    onClosing: e => { if (d.beschaeftigt && d.beschaeftigt !== "suchen") { e.accepted = false; hinweis.zeige("Einen Moment noch. Das hier muss erst fertig werden.", false); } else Qt.quit(); }

    function gehe(s) { D.vergissFehler(); seite = s; rolle.contentY = 0; }
    function richteEin(s) {
        if (!d.bereit) { danach = s; D.holeBaustein(); return; }
        if (s === "einrichten") ein.beginne(); else { alt.leere(); altpw.text = ""; D.vergissGefundene(); }
        gehe(s);
    }
    readonly property bool bereit: d.bereit
    onBereitChanged: if (bereit && danach) { const s = danach; danach = null; richteEin(s); }
    function zeigeHolen(id) { gehe("holen"); D.blicke(id); }
    function frage(titel, text, ja, tu) { fr.titel = titel; fr.text = text; fr.ja = ja; fr.tu = tu; fr.open(); }
    function zeigeText(titel, text) { tx.titel = titel; tx.text = text; tx.open(); }
    function zeigePasswort(id) { pwseite.kennung = id; pwneu.leere(); gehe("passwort"); }
    function zeigeZettel(id) { zettelseite.kennung = id; zettelneu.neu(); gehe("zettel"); }
    function zeigeAuswahl() { aus.was = d.was; aus.alles = !d.was.length; aus.ohne = d.ohne.join("\n"); gehe("auswahl"); }
    Connections {
        target: D
        function onMeldung(t, z) { hinweis.zeige(t, false); }
        function onNachVorn() { w.show(); w.raise(); w.requestActivate(); }
        function onSeite(s) { w.gehe(s); }
        function onPasswortNoetig(id) { pf.kennung = id; pf.open(); pft.text = ""; pft.forceActiveFocus(); }
        function onPasswortDa() { pf.close(); }
        function onVerlust(name, text) { w.frage("Das würdest du verlieren", text, "Trotzdem zurückgehen", () => D.trotzdemZurueck(name)); }
        function onGeholt(g) { fertig.g = g; fertig.open(); }
        function onDuennung(x) {
            if (!x.weg.length) hinweis.zeige("Es gibt keine Stände, die nach den Regeln wegkönnen.", false);
            else w.frage(x.weg.length === 1 ? "Einen alten Stand endgültig löschen?" : x.weg.length + " alte Stände endgültig löschen?", "Es bleiben " + x.bleibt + " Stände: die neuesten und je einer für frühere Tage, Wochen, Monate und Jahre. Gelöscht werden die von: " + x.weg.slice(0, 12).join(", ") + (x.weg.length > 12 ? " und weitere." : "."), "Endgültig löschen", () => D.duenneAus(x.ziel));
        }
    }
    Shortcut { sequence: "Esc"; onActivated: if (w.seite === "einrichten" ? !ein.zurueck() : !["uebersicht", "rueckweg", "erklaerung"].includes(w.seite)) w.gehe("uebersicht"); else if (["uebersicht", "rueckweg", "erklaerung"].includes(w.seite)) w.close() }
    Shortcut { sequences: ["Ctrl+W", "Ctrl+Q"]; onActivated: w.close() }
    Shortcut { sequence: "Ctrl+1"; onActivated: w.gehe("uebersicht") }
    Shortcut { sequence: "Ctrl+2"; onActivated: w.gehe("rueckweg") }
    Shortcut { sequence: "Ctrl+3"; onActivated: w.gehe("erklaerung") }

    Rectangle { width: parent.width; height: 180; gradient: Gradient { GradientStop { position: 0; color: Qt.alpha(F.akzent, F.dunkel ? .16 : .12) } GradientStop { position: 1; color: Qt.alpha(F.akzent, 0) } } }

    ColumnLayout {
        anchors { fill: parent; margins: 14 }
        spacing: 12
        RowLayout {
            spacing: 6
            Repeater {
                model: [["uebersicht", "Meine Dateien", "ordner"], ["rueckweg", "Rückweg nach Updates", "widerruf"], ["erklaerung", "So geht’s", "tipp"]]
                Taster { required property var modelData; hoehe: 38; zeichen: modelData[2]; wort: modelData[1]; an: w.seite === modelData[0] || modelData[0] === "uebersicht" && !["rueckweg", "erklaerung"].includes(w.seite); onClicked: w.gehe(modelData[0]) }
            }
            Item { Layout.fillWidth: true }
        }
        Rectangle {
            visible: w.d.fehler !== ""
            Layout.fillWidth: true; implicitHeight: Math.max(ft.implicitHeight + 22, 44); radius: F.ecke
            color: Qt.tint(F.karte, Qt.alpha("#e5484d", .16)); border.color: Qt.alpha("#e5484d", .5)
            Absatz { id: ft; x: 16; width: parent.width - 66; anchors.verticalCenter: parent.verticalCenter; text: w.d.fehler }
            Taster { anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } hoehe: 32; zeichen: "zu"; hilfe: "Schließen"; onClicked: D.vergissFehler() }
        }

        Holen { visible: w.seite === "holen"; Layout.fillWidth: true; Layout.fillHeight: true; onHolen: pfade => { wohin.pfade = pfade; wohin.ort = "neu"; wohin.bei = "beide"; wohin.open(); } }

        Flickable {
            id: rolle
            visible: w.seite !== "holen"
            Layout.fillWidth: true; Layout.fillHeight: true
            contentHeight: inhalt.implicitHeight + 16
            clip: true; boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: Rollbalken {}
            ColumnLayout {
                id: inhalt
                width: Math.min(rolle.width - 14, 760)
                x: Math.max(0, (rolle.width - 14 - width) / 2)
                Uebersicht { visible: w.seite === "uebersicht"; fenster: w; Layout.fillWidth: true }
                Einrichten { id: ein; visible: w.seite === "einrichten"; Layout.fillWidth: true }
                Rueckweg { visible: w.seite === "rueckweg"; fenster: w; Layout.fillWidth: true }
                Merkblatt { visible: w.seite === "erklaerung"; Layout.fillWidth: true }

                // ---- Ein vorhandenes Backup
                ColumnLayout {
                    visible: w.seite === "verbinden"
                    spacing: 14
                    Absatz { text: "Wo liegt dein Backup?"; font.pixelSize: 21; font.weight: Font.DemiBold; lineHeight: 1 }
                    Ortswahl { id: alt; suche: true; visible: !w.d.gefunden.length; Layout.fillWidth: true }
                    ColumnLayout {
                        id: gef
                        property int nr: 0
                        visible: w.d.gefunden.length > 0
                        spacing: 9
                        Repeater { model: w.d.gefunden; Wahl { required property var modelData; required property int index; zeichen: "schild"; name: modelData.titel; hilfe: modelData.pfad; an: gef.nr === index; onGeklickt: gef.nr = index } }
                    }
                    ColumnLayout {
                        visible: w.d.gefunden.length > 0 || !!alt.ziel && alt.ziel.art === "fern"
                        spacing: 8
                        Absatz { text: "Gib das Backup-Passwort ein oder den Rettungsschlüssel von deinem Zettel. Ist das Backup ungeschützt, lass das Feld leer." }
                        Feld { id: altpw; Layout.fillWidth: true; placeholderText: "Passwort oder Rettungsschlüssel"; echoMode: altz.an ? TextInput.Normal : TextInput.Password; onAccepted: w.verbinde() }
                        Haken { id: altz; text: "Zeigen"; onGeklickt: an = !an }
                    }
                }
                // ---- Passwort ändern
                ColumnLayout {
                    id: pwseite
                    property string kennung: ""
                    visible: w.seite === "passwort"
                    spacing: 14
                    Absatz { text: "Neues Passwort für dein Backup"; font.pixelSize: 21; font.weight: Font.DemiBold; lineHeight: 1 }
                    Absatz { readonly property var ziel: w.d.ziele.find(z => z.id === pwseite.kennung); text: ziel && ziel.mitzettel ? "Dein Rettungszettel bleibt gültig. Hebe ihn weiter gut auf." : "Das alte gilt danach nicht mehr. Dein Rettungszettel bleibt gültig." }
                    Passwort { id: pwneu; Layout.fillWidth: true }
                }
                // ---- Neuer Zettel
                ColumnLayout {
                    id: zettelseite
                    property string kennung: ""
                    visible: w.seite === "zettel"
                    spacing: 14
                    Absatz { text: "Neuer Rettungszettel"; font.pixelSize: 21; font.weight: Font.DemiBold; lineHeight: 1 }
                    Absatz { text: "Ist der alte verloren oder hat ihn jemand gesehen, mach dir hier einen neuen. Der alte gilt danach nicht mehr." }
                    Schluessel { id: zettelneu; name: { const z = w.d.ziele.find(z => z.id === zettelseite.kennung); return z ? z.name : "Backup"; } Layout.fillWidth: true }
                }
                // ---- Was wird gesichert?
                ColumnLayout {
                    id: aus
                    property bool alles: true
                    property var was: []
                    property string ohne: ""
                    visible: w.seite === "auswahl"
                    spacing: 10
                    Connections { target: D; function onGewaehlt(wofuer, pfad) { if (wofuer === "auswahl" && !aus.was.includes(pfad)) aus.was = aus.was.concat([pfad]); if (wofuer === "ohne" && !of.text.split("\n").includes(pfad)) of.text = (of.text.trim() ? of.text.trim() + "\n" : "") + pfad; } }
                    Absatz { text: "Was soll ins Backup?"; font.pixelSize: 21; font.weight: Font.DemiBold; lineHeight: 1 }
                    Wahl { zeichen: "heim"; name: "Alles, was mir gehört (empfohlen)"; an: aus.alles; onGeklickt: aus.alles = true }
                    Wahl { zeichen: "ordner"; name: "Nur bestimmte Ordner"; an: !aus.alles; onGeklickt: aus.alles = false }
                    Flow {
                        visible: !aus.alles
                        Layout.fillWidth: true; Layout.leftMargin: 14
                        spacing: 14
                        Repeater {
                            model: D.ordner.concat(aus.was.filter(p => !D.ordner.some(o => o.pfad === p)).map(p => ({ pfad: p, name: p })))
                            Haken { required property var modelData; text: modelData.name; an: aus.was.includes(modelData.pfad); onGeklickt: aus.was = an ? aus.was.filter(p => p !== modelData.pfad) : aus.was.concat([modelData.pfad]) }
                        }
                        Taster { hoehe: 26; zeichen: "plus"; wort: "Anderer Ordner"; onClicked: D.frageOrdner("auswahl", "Welcher Ordner soll mit?") }
                    }
                    Karte {
                        T { text: "Das kommt nicht mit"; font.pixelSize: 15; font.weight: Font.DemiBold }
                        Repeater {
                            model: w.d.e.muell ? w.d.muell : []
                            ColumnLayout { required property var modelData; spacing: 0; Absatz { text: "• " + modelData[0]; font.pixelSize: 13 } Absatz { visible: w.d.bastler; text: modelData[1]; color: F.neben; font.pixelSize: 11 } }
                        }
                        Absatz { Layout.topMargin: 4; text: w.d.bastler ? "Außerdem nicht, je Zeile ein Ordner oder ein Muster wie *.iso:" : "Außerdem nicht:"; font.pixelSize: 13 }
                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: Math.max(60, of.implicitHeight + 18); radius: F.klein; color: "transparent"; border.width: of.activeFocus ? 2 : 1; border.color: of.activeFocus ? F.akzent : F.linie
                            TextEdit { id: of; anchors { fill: parent; margins: 9 } text: aus.ohne; color: F.text; font.family: F.d.schrift; font.pixelSize: 13; selectByMouse: true }
                        }
                        Knopf { text: "Ordner aussuchen"; onClicked: D.frageOrdner("ohne", "Welcher Ordner soll nicht mit?") }
                    }
                }
            }
        }

        // ---- Fußzeile der Seiten mit „Weiter“
        RowLayout {
            visible: ["einrichten", "verbinden", "passwort", "zettel", "auswahl", "holen"].includes(w.seite)
            spacing: 10
            Knopf { text: "Zurück"; enabled: !w.d.beschaeftigt; onClicked: { if (w.seite === "einrichten" && ein.zurueck()) return; if (w.seite === "verbinden" && w.d.gefunden.length) { D.vergissGefundene(); return; } w.gehe("uebersicht"); } }
            Balken { visible: !!w.d.beschaeftigt; Layout.maximumWidth: 260 }
            Balken { visible: !w.d.beschaeftigt && w.seite === "holen" && !!w.d.lauf; anteil: w.d.lauf ? w.d.lauf.anteil : -1; Layout.maximumWidth: 260 }
            T { Layout.fillWidth: true; color: F.neben; text: w.d.beschaeftigt === "einrichten" ? "Das Backup wird angelegt …" : w.d.beschaeftigt ? "Einen Moment …" : w.seite === "holen" && w.d.lauf ? w.d.lauf.text : "" }
            Knopf { visible: w.seite === "holen" && !!w.d.lauf; text: "Anhalten"; onClicked: D.halteAn() }
            Knopf {
                id: weiter
                visible: w.seite !== "holen"
                betont: true
                text: w.seite === "einrichten" ? (ein.letzter ? "Backup starten" : "Weiter") : w.seite === "verbinden" ? (w.d.gefunden.length || alt.ziel && alt.ziel.art === "fern" ? "Verbinden" : "Weiter") : w.seite === "zettel" ? "Der neue Zettel gilt" : "Speichern"
                enabled: !w.d.beschaeftigt && (w.seite === "einrichten" ? ein.kann : w.seite === "verbinden" ? w.d.gefunden.length > 0 || !!alt.ziel : w.seite === "passwort" ? pwneu.fertig : w.seite === "zettel" ? zettelneu.fertig : aus.alles || aus.was.length > 0)
                onClicked: {
                    if (w.seite === "einrichten") ein.weiter();
                    else if (w.seite === "verbinden") w.verbinde();
                    else if (w.seite === "passwort") D.aenderePasswort(pwseite.kennung, pwneu.wort);
                    else if (w.seite === "zettel") D.erneuereZettel(zettelseite.kennung);
                    else { D.stelle("was", aus.alles ? [] : aus.was); D.stelle("ohne", of.text.split("\n").map(z => z.trim()).filter(z => z)); w.gehe("uebersicht"); }
                }
            }
        }
    }
    function verbinde() {
        if (alt.ziel && alt.ziel.art === "fern") D.verbinde(JSON.stringify(alt.ziel), altpw.text);
        else if (d.gefunden.length) { const g = d.gefunden[gef.nr] || d.gefunden[0]; D.verbinde(JSON.stringify(g), altpw.text); }
        else if (alt.ziel) { gef.nr = 0; D.sucheBackups(JSON.stringify(alt.ziel)); }
    }

    Menuekarte { id: menue }
    Hinweis { id: hinweis; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 26 } }

    component Rahmen: Tafel {
        id: rahmen
        default property alias teile: spalte.data
        property alias abstand: spalte.spacing
        width: Math.min(500, w.width - 40); height: spalte.implicitHeight + 84
        ColumnLayout { id: spalte; y: 40; width: rahmen.availableWidth; spacing: 14 }
    }
    Rahmen {
        id: fr
        property string text; property string ja; property var tu
        abstand: 18
        Absatz { text: fr.text }
        RowLayout { spacing: 8; Item { Layout.fillWidth: true } Knopf { text: "Abbrechen"; onClicked: fr.close() } Knopf { text: fr.ja; betont: true; onClicked: { fr.close(); fr.tu(); } } }
    }
    Rahmen {
        id: tx
        property string text
        Flickable { Layout.fillWidth: true; implicitHeight: Math.min(360, tt.implicitHeight); contentHeight: tt.implicitHeight; clip: true; ScrollBar.vertical: Rollbalken {} Absatz { id: tt; width: parent.width - 12; wrapMode: Text.WrapAnywhere; text: tx.text; font.pixelSize: 12 } }
    }
    Rahmen {        // das Passwort fehlt im Schlüsselbund
        id: pf
        property string kennung
        titel: "Wie heißt das Backup-Passwort?"
        abstand: 14
        Absatz { text: "Rastona kennt es auf diesem Rechner nicht. Der Rettungsschlüssel von deinem Zettel geht auch." }
        Feld { id: pft; Layout.fillWidth: true; echoMode: TextInput.Password; placeholderText: "Passwort oder Rettungsschlüssel"; onAccepted: D.oeffneMit(pf.kennung, text) }
        T { Layout.fillWidth: true; visible: w.d.fehler !== ""; text: w.d.fehler; wrapMode: Text.Wrap; color: F.dunkel ? "#ff8a8a" : "#c42b1c" }
        RowLayout { spacing: 8; Item { Layout.fillWidth: true } Knopf { text: "Abbrechen"; onClicked: pf.close() } Knopf { text: "Öffnen"; betont: true; enabled: pft.text !== "" && !w.d.beschaeftigt; onClicked: D.oeffneMit(pf.kennung, pft.text) } }
    }
    Rahmen {        // wohin zurückholen?
        id: wohin
        property var pfade: []
        property string ort: "neu"
        property string ordner: ""
        property string bei: "beide"
        titel: "Wohin damit?"
        Connections { target: D; function onGewaehlt(wofuer, pfad) { if (wofuer === "wohin") { wohin.ordner = pfad; wohin.ort = "anders"; } } }
        abstand: 9
        Wahl { zeichen: "neuordner"; name: "In einen neuen Ordner"; hilfe: "In deinem persönlichen Ordner entsteht „Zurückgeholt …“. Nichts anderes ändert sich."; an: wohin.ort === "neu"; onGeklickt: wohin.ort = "neu" }
        Wahl { zeichen: "widerruf"; name: "An den alten Platz"; hilfe: "Was fehlt, kommt wieder dorthin, wo es war."; an: wohin.ort === "alt"; onGeklickt: wohin.ort = "alt" }
        ColumnLayout {
            visible: wohin.ort === "alt"
            Layout.leftMargin: 22
            spacing: 7
            T { text: "Und wenn dort schon eine andere Fassung liegt?"; color: F.neben }
            Haken { text: "Beide behalten"; an: wohin.bei === "beide"; onGeklickt: wohin.bei = "beide" }
            Haken { text: "Die jetzige behalten, nur Fehlendes holen"; an: wohin.bei === "fehlende"; onGeklickt: wohin.bei = "fehlende" }
            Haken { text: "Die aus dem Backup nehmen, die jetzige in den Papierkorb"; an: wohin.bei === "ersetzen"; onGeklickt: wohin.bei = "ersetzen" }
        }
        Wahl { zeichen: "ordner"; name: wohin.ort === "anders" ? wohin.ordner : "Anderer Ordner …"; an: wohin.ort === "anders"; onGeklickt: D.frageOrdner("wohin", "Wohin mit den Dateien?") }
        RowLayout { Layout.topMargin: 8; spacing: 8; Item { Layout.fillWidth: true } Knopf { text: "Abbrechen"; onClicked: wohin.close() } Knopf { text: "Zurückholen"; betont: true; onClicked: { wohin.close(); D.hole(JSON.stringify(wohin.pfade), wohin.ort === "neu" ? D.w.heim : wohin.ort === "anders" ? wohin.ordner : "", wohin.bei); } } }
    }
    Rahmen {
        id: fertig
        property var g: ({ dateien: 0, soll: 0, neu: 0, schonda: 0, daneben: 0, ersetzt: 0, gelassen: 0, ort: "", unvollstaendig: false, text: "" })
        readonly property bool eigen: g.neu + g.schonda + g.daneben + g.ersetzt + g.gelassen > 0
        titel: g.unvollstaendig ? "Nicht alles kam zurück" : "Deine Dateien sind wieder da"
        abstand: 9
        Absatz { text: fertig.g.unvollstaendig ? fertig.g.dateien + " von " + fertig.g.soll + " Dateien ließen sich retten. " + fertig.g.text : (fertig.g.dateien === 1 ? "Die Datei ist zurück" : fertig.g.dateien + " Dateien sind zurück") + " und geprüft." }
        Absatz { visible: fertig.eigen && fertig.g.schonda > 0; text: fertig.g.schonda === 1 ? "Eine war schon genauso da." : fertig.g.schonda + " waren schon genauso da."; color: F.neben }
        Absatz { visible: fertig.g.daneben > 0; text: fertig.g.daneben === 1 ? "Eine gab es in einer anderen Fassung. Die aus dem Backup liegt daneben und heißt „… (Backup …)“." : fertig.g.daneben + " gab es in einer anderen Fassung. Die aus dem Backup liegen daneben und heißen „… (Backup …)“."; color: F.neben }
        Absatz { visible: fertig.g.ersetzt > 0; text: fertig.g.ersetzt === 1 ? "Eine wurde ausgetauscht. Die bisherige liegt im Papierkorb." : fertig.g.ersetzt + " wurden ausgetauscht. Die bisherigen liegen im Papierkorb."; color: F.neben }
        Absatz { visible: fertig.g.gelassen > 0; text: fertig.g.gelassen === 1 ? "Eine gab es in einer anderen Fassung. Sie blieb, wie sie war." : fertig.g.gelassen + " gab es in einer anderen Fassung. Sie blieben, wie sie waren."; color: F.neben }
        Absatz { text: "Ort: " + fertig.g.ort; color: F.neben; wrapMode: Text.WrapAnywhere }
        RowLayout { Layout.topMargin: 8; spacing: 8; Item { Layout.fillWidth: true } Knopf { text: "Schließen"; onClicked: fertig.close() } Knopf { text: "In „Dateien“ zeigen"; betont: true; onClicked: { D.zeigeInDateien(fertig.g.ort); fertig.close(); } } }
    }
}
