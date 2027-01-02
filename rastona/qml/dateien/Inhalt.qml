import QtQuick
import QtQuick.Controls.Basic

// Alles unter den Reitern: Werkzeuge, Seitenleiste, Dateien, Vorschau und Fußzeile.
Item {
    id: i
    readonly property var i_: i
    readonly property var befehle_: befehle
    property var fenster
    property var blick
    readonly property bool start: !!blick && blick.start && !blick.suche
    readonly property var gewaehlt: blick ? blick.gewaehlt : []
    readonly property var uris: blick ? blick.uris : []
    readonly property bool darf: !!blick && blick.schreibbar

    readonly property bool aendern: darf || !!blick && blick.etikett        // die gewählten Dateien ändern, auch wenn der Ort nur eine Liste ist
    readonly property bool nackt: !!fenster && fenster.nackt         // nur Terminals und Browser: kein Weg, keine Werkzeuge, keine Seitenleiste
    readonly property bool gastvorn: !!fenster && !!fenster.gast
    readonly property int rand: fenster ? fenster.rand : 0
    property var flaeche: null                      // die Dateiansicht des Ordners, dem die Werkzeuge gelten
    function findeFlaeche() { for (let n = 0; n < halben.count; n++) { const h = halben.itemAt(n); if (h && h.blick === blick) { flaeche = h.flaeche; return; } } flaeche = null; }
    onBlickChanged: findeFlaeche()
    // Wo die Felder liegen, gemessen am Fenster; für Gäste ohne den Rahmen und die Namenszeile
    readonly property var felderplaetze: flaechenkarte.lage.felder.map(p => ({ feld: p.feld, x: flaechenkarte.x + p.x, y: y + flaechenkarte.y + p.y, b: p.b, h: p.h }))
    readonly property var gastplaetze: {
        const k = flaechenkarte.zwei ? kopfhoehe : 0, s = flaechenkarte.zwei ? 2 : 0;
        return felderplaetze.filter(p => p.feld.gast).map(p => ({ feld: p.feld, x: p.x + s, y: p.y + k, b: p.b - 2 * s, h: p.h - k - s }));
    }
    readonly property int kopfhoehe: 30
    // Fremde Fenster liegen über allem, was dieses hier zeichnet. Für Menüs und Meldungen bekommen sie Löcher.
    readonly property var loecher: {
        if (!gastplaetze.length) return [];
        const p = [karte, dialog, erweitert, umbenenner, palette, schnell].filter(p => p.visible).map(p => [p.x - 1, p.y - 1, p.width + 2, p.height + 2]);
        return p.concat([hinweis, auftraege].filter(e => e.visible).map(e => [e.x, y + e.y, e.width, e.height]));
    }
    readonly property bool bastler: D.werte.bastler
    readonly property bool breit: !!fenster && fenster.width >= 1060

    function fokus() { Qt.callLater(() => { findeFlaeche(); if (flaeche && !gastvorn && !pfad.tippt && !zeile.an_ && ![karte, schnell, dialog, erweitert, umbenenner, palette].some(p => p.visible)) flaeche.forceActiveFocus(); }); }
    function zeigeTasten() { dialog.tasten(); }
    function zeigeErweitert(seite) { erweitert.seite = seite || 0; erweitert.open(); }
    function zeigePalette() { palette.open(); }
    function zeigeUmbenenner() { umbenenner.zeige(blick, uris); }
    function filtere() { filter.an = true; filterfeld.forceActiveFocus(); filterfeld.selectAll(); }
    function befehlszeile() { if (zeile.visible && zeile.an_) D.setze("befehlszeile", false); else { D.setze("befehlszeile", true); zeile.an(); } }
    function waehleMuster() {
        dialog.frage({ zeichen: "haken", titel: "Nach Muster auswählen", text: "Zum Beispiel: *.jpg, größe:>10mb, seit:7t, typ:bild", feld: "Muster", ja: "Auswählen",
                       pruefe: t => blick.waehleMuster(t) ? "" : "Dazu passt hier nichts." });
    }
    function etikettiere() {
        const u = uris;
        dialog.frage({ zeichen: "fahne", titel: "Etiketten", text: "Mehrere mit Komma trennen. Sie erscheinen links in der Leiste.", feld: "Zum Beispiel: Schule, wichtig", leer: true, wert: D.etikettenVon(u[0]), ja: "Speichern",
                       pruefe: t => { D.etikettiere(u, t); return ""; } });
    }
    function nachPfad(was) {
        const u = uris;
        dialog.frage({ zeichen: "ordner", titel: was === "kopieren" ? "Kopieren nach" : "Verschieben nach", feld: "Ordner, zum Beispiel ~/Bilder", wert: (fenster.drueben || blick).pfad, ja: was === "kopieren" ? "Kopieren" : "Verschieben", pruefe: t => D.nachPfad(u, t, was) });
    }
    function frageGit() {
        dialog.frage({ zeichen: "schild", titel: "Diesem Ordner vertrauen?", text: blick.gitfremd + "\n\nGit kann Befehle starten, die in diesem Ordner hinterlegt sind. Vertraue nur Ordnern, die von dir oder von bekannten Leuten stammen.", ja: "Vertrauen", tu: () => D.vertraueGit(blick, true) });
    }
    function verbinde() {
        dialog.frage({ zeichen: "welt", titel: "Mit Server verbinden", text: "Adresse mit Art davor: smb://, sftp://, ftp:// oder davs://", feld: "sftp://rechner/ordner", ja: "Verbinden", pruefe: t => blick.geheZuText(t) || "" });
    }
    function netzlaufwerk() {
        dialog.frage({ zeichen: "welt", titel: "Netzlaufwerk hinzufügen", text: "Schreib erst den Computer, dann einen Schrägstrich, dann den Ordner. Rastona merkt sich nur die Adresse, nie dein Passwort.", feld: "Zum Beispiel: nas/Bilder", ja: "Hinzufügen", pruefe: t => D.neuerNetzlink(blick, t) });
    }
    function nenneLink(d) {
        dialog.frage({ zeichen: "umbenennen", titel: "Wie soll der Link heißen?", text: "Der Ordner selbst behält seinen Namen.", feld: "Neuer Name", wert: d.name, ja: "Umbenennen", pruefe: t => D.nenneLink(d.uri, t) });
    }
    function tippePfad() { pfad.tippe(); }
    function sucheAn() { suche.forceActiveFocus(); suche.selectAll(); }
    function oeffne(neu) {
        const ordner = gewaehlt.filter(z => z.ordner), dateien = gewaehlt.filter(z => !z.ordner);
        if (blick.papierkorb) { if (gewaehlt.length) eigenschaften(); return; }
        if (dateien.length)
            D.oeffne(dateien.map(z => z.uri));
        if (ordner.length === 1 && !dateien.length && !neu)
            blick.gehe(ordner[0].uri);
        else
            for (const o of ordner)
                fenster.neuerReiter(o.uri, true);
    }
    function loesche(endgueltig) {
        if (!uris.length) return;
        if (!aendern && !blick.papierkorb) { hinweis.zeige("Dieser Ordner ist geschützt. Du darfst hier nichts löschen.", false); return; }
        const u = uris;
        if (!endgueltig && !blick.papierkorb) {
            if (D.werte.loeschfrage)
                dialog.frage({ zeichen: "muell", titel: u.length === 1 ? "„" + gewaehlt[0].name + "“ in den Papierkorb?" : u.length + " Elemente in den Papierkorb?", ja: "In den Papierkorb", tu: () => D.loesche(u, false) });
            else D.loesche(u, false);
            return;
        }
        dialog.frage({ zeichen: "muell", titel: u.length === 1 ? "„" + gewaehlt[0].name + "“ endgültig löschen?" : u.length + " Elemente endgültig löschen?",
                       text: "Das lässt sich nicht rückgängig machen.", ja: "Endgültig löschen", rot: true, tu: () => D.loesche(u, true) });
    }
    function benenne() {
        if (!uris.length) return;
        if (!aendern) { hinweis.zeige("Dieser Ordner ist geschützt. Du darfst hier nichts umbenennen.", false); return; }
        if (uris.length === 1) { flaeche.benenne(blick.fokus); return; }
        const u = uris;
        dialog.frage({ zeichen: "umbenennen", titel: u.length + " Elemente umbenennen", text: "Rastona hängt an jeden Namen eine Nummer: Urlaub 1, Urlaub 2, …", feld: "Neuer Name", ja: "Umbenennen",
                       pruefe: t => D.benenneViele(blick, u, t) });
    }
    function eigenschaften() { if (uris.length) dialog.eigenschaften(uris[0]); else if (!start) dialog.eigenschaften(blick.uri); }
    function oeffnenMit(z) { dialog.programme(uris, z.mime, z.name); }

    // ---- Menüs
    function sortiermenue() {
        const s = D.werte;
        const mehr = { erstellt: "Erstellt", endung: "Endung", rechte: "Rechte", besitzer: "Besitzer", etikett: "Etikett" };
        const spalten = [["name", "Name"], ["zeit", "Geändert"], ["umfang", "Größe"], ["typ", "Art"]].concat(s.spalten.filter(x => mehr[x]).map(x => [x, mehr[x]]));
        return spalten.map(x => ({ name: x[1], haken: s.spalte === x[0], tu: () => D.setze("spalte", x[0]) }))
            .concat([{ trenner: true }, { name: "Aufsteigend", haken: !s.absteigend, tu: () => D.setze("absteigend", false) }, { name: "Absteigend", haken: s.absteigend, tu: () => D.setze("absteigend", true) }]);
    }
    function neumenue() {
        return [{ name: "Ordner", zeichen: "neuordner", taste: "Strg+Umschalt+N", tu: () => D.neu(blick, "ordner", "") },
                { name: "Textdatei", zeichen: "neublatt", tu: () => D.neu(blick, "Neue Datei.txt", "") }]
            .concat(D.vorlagen.map(v => ({ name: v.name, zeichen: "blatt", tu: () => D.neu(blick, v.datei, v.pfad) })));
    }
    function mehrmenue() {
        const m = id => befehle.menue(id);
        return [{ name: "Alles auswählen", zeichen: "haken", taste: "Strg+A", aus: start, tu: () => blick.waehleAlle() },
                Object.assign(m("fensterneu"), {}), Object.assign(m("versteckte"), { zeichen: "", haken: D.werte.versteckte }), m("fresser"), m("netzlaufwerk"), { trenner: true },
                fenster.blatt.felder.length !== 2 ? m("halbieren") : null, fenster.blatt.felder.length < 4 ? m("vierteln") : null, fenster.geteilt ? m("eins") : null, { trenner: true }]
            .concat(bastler ? [m("palette"), fenster.drueben ? m("vergleich") : null,
                               { name: "Werkzeuge", zeichen: "zahnrad", unter: ["filter", "muster", "umkehren", "doppelte", "zeile", "terminal", "spalten", "server", "verwalter"].map(m) }, { trenner: true }] : [])
            .concat([m("hilfe"), Object.assign(m("erweitert"), { name: "Erweitert …" })]);
    }
    function menue(x, y) {
        const z = gewaehlt[0], n = uris.length, b = blick;
        if (b.papierkorb) {
            karte.zeige(n ? [{ name: "Zurückholen", zeichen: "widerruf", fett: true, tu: () => D.holeZurueck(uris) }, { trenner: true },
                             { name: "Endgültig löschen", zeichen: "muell", taste: "Entf", rot: true, tu: () => loesche(true) }, { name: "Eigenschaften", zeichen: "info", tu: eigenschaften }]
                          : [{ name: "Papierkorb leeren", zeichen: "muell", rot: true, aus: !b.anzahl, tu: leere }], x, y);
            return;
        }
        if (!n) {
            karte.zeige([{ name: "Neu", zeichen: "plus", unter: neumenue(), aus: !darf }, { trenner: true },
                         { name: "Einfügen", zeichen: "einfuegen", taste: "Strg+V", aus: !darf || !D.einfuegbar, tu: () => D.fuegeEin(b) },
                         { name: "Sortieren", zeichen: "sortieren", unter: sortiermenue() }, { trenner: true },
                         D.ruecknahme ? { name: "Rückgängig: " + D.ruecknahme, zeichen: "widerruf", taste: "Strg+Z", tu: () => D.nimmZurueck() } : null,
                         { name: "Neu laden", zeichen: "neustart", taste: "F5", tu: () => b.neuLaden() },
                         pfad.merkbar ? { name: pfad.gemerkt ? "Kein Lieblingsordner mehr" : "Zu den Lieblingsordnern", zeichen: "stern", tu: () => D.favorit(b.uri, !pfad.gemerkt) } : null,
                         bastler ? { name: "Werkzeuge", zeichen: "zahnrad", unter: ["terminal", "einverknuepfen", "filter", "muster", "doppelte", "server", "verwalter"].map(k => befehle.menue(k)) } : null,
                         { name: "Eigenschaften", zeichen: "info", tu: eigenschaften }], x, y);
            return;
        }
        const ordner = gewaehlt.every(e => e.ordner), eins = n === 1;
        const eigene = bastler ? befehle.gueltig.filter(e => e.id.startsWith("eigene:") && befehle.geht(e)).map(e => befehle.menue(e.id)) : [];
        const progs = eins && !z.ordner ? D.programmeFuer(z.mime, false).slice(0, 6) : [];
        karte.zeige([
            { name: "Öffnen", zeichen: ordner ? "ordner" : "blatt", taste: "Eingabe", fett: true, tu: () => oeffne(false) },
            eins && !ordner ? { name: "Öffnen mit", zeichen: "kacheln", unter: progs.map(p => ({ name: p.name, bild: D.symbol(p.bild), tu: () => D.oeffneMit(uris, p.id, z.mime, false) }))
                                .concat([{ trenner: true }, { name: "Anderes Programm …", zeichen: "lupe", tu: () => oeffnenMit(z) }]) } : null,
            z.gruppe === "bild" && eins && z.uri.startsWith("file:") ? { name: "Bemalen", zeichen: "stift", tu: () => D.bemale(z.uri) } : null,
            D.kiDa && !gewaehlt.some(e => e.ordner) && uris.every(u => u.startsWith("file:")) ? { name: "KI dazu fragen …", zeichen: "ki", tu: () => D.frageKi(uris) } : null,
            b.suche || b.etikett ? { name: "Ordner dazu zeigen", zeichen: "ordner", tu: () => b.zeigeImOrdner(z.uri) } : null,
            z.gruppe === "archiv" && eins && D.packen ? { name: "Hier auspacken", zeichen: "archiv", aus: !darf, tu: () => D.archiv(uris, true) } : null,
            { trenner: true },
            { name: "Kopieren", zeichen: "kopieren", taste: "Strg+C", tu: () => D.kopiere(uris, false) },
            { name: "Ausschneiden", zeichen: "schere", taste: "Strg+X", aus: !aendern, tu: () => D.kopiere(uris, true) },
            { name: "Umbenennen", zeichen: "umbenennen", taste: "F2", aus: !aendern, tu: benenne },
            { name: "Löschen", zeichen: "muell", taste: "Entf", aus: !aendern, rot: true, tu: () => loesche(false) },
            { trenner: true }
        ].concat(eigene.length ? eigene.concat([{ trenner: true }]) : []).concat([
            bastler ? { name: "Werkzeuge", zeichen: "zahnrad", unter: ["umbenenner", "etikett", "verknuepfen", "kopierenach", "schiebenach"].concat(fenster.drueben ? ["kopierdrueben", "schiebdrueben"] : []).map(k => befehle.menue(k)) } : null,
            { name: "Weitere", zeichen: "mehr", unter: [
                ordner ? { name: "In neuem Reiter öffnen", zeichen: "neureiter", tu: () => oeffne(true) } : null,
                ordner && eins ? { name: "In neuem Fenster öffnen", zeichen: "fenster", tu: () => D.fensterFuer(z.uri) } : null,
                ordner && eins ? { name: D.gemerkt(z.uri) ? "Kein Lieblingsordner mehr" : "Zu den Lieblingsordnern", zeichen: "stern", tu: () => D.favorit(z.uri, !D.gemerkt(z.uri)) } : null,
                ordner ? { farben: f => D.faerbe(uris, f) } : null,
                z.gruppe === "bild" && eins ? { name: "Als Hintergrundbild", zeichen: "bild", tu: () => D.alsHintergrund(z.uri) } : null,
                !gewaehlt.some(e => e.ordner) ? { name: "Ans Handy schicken", zeichen: "handy", tu: () => D.ansHandy(uris) } : null,
                D.packen ? { name: "Einpacken …", zeichen: "paket", tu: () => D.archiv(uris, false) } : null,
                eins && !ordner && z.uri.startsWith("file:") ? { name: "Frühere Fassungen …", zeichen: "uhr", tu: () => D.fruehere(z.uri) } : null,
                uris.every(u => u.startsWith("file:")) ? { name: "Verschlüsseln …", zeichen: "schloss", tu: () => D.verschluesseln(uris) } : null,
                { name: "Pfad kopieren", zeichen: "text", tu: () => D.kopiereText(uris.map(u => D.pfadVon(u)).join("\n")) },
                bastler ? { name: "Nur den Namen kopieren", zeichen: "text", tu: () => D.kopiereText(uris.map(u => D.dateiname(u)).join("\n")) } : null,
                bastler ? { name: "Pfad mit Anführungszeichen kopieren", zeichen: "text", tu: () => D.kopiereText(uris.map(u => "'" + D.pfadVon(u).replace(/'/g, "'\\''") + "'").join(" ")) } : null
            ].filter(e => e) },
            { name: "Eigenschaften", zeichen: "info", taste: "Alt+Eingabe", tu: eigenschaften }
        ]), x, y);
    }
    function leere() {
        dialog.frage({ zeichen: "muell", titel: "Papierkorb leeren?", text: "Alles darin ist danach endgültig weg.", ja: "Papierkorb leeren", rot: true, tu: () => D.leerePapierkorb() });
    }

    // ---- Zeile 1: Weg und Suche
    Item {
        id: weg
        visible: !i.nackt
        width: parent.width; height: visible ? 44 : 0
        Row {
            id: pfeile
            x: 12; anchors.verticalCenter: parent.verticalCenter; spacing: 2
            Taster { zeichen: "links"; hilfe: "Zurück (Alt+←)"; enabled: !!i.blick && i.blick.zurueckMoeglich; onClicked: i.blick.zurueck() }
            Taster { zeichen: "rechts"; hilfe: "Vor (Alt+→)"; enabled: !!i.blick && i.blick.vorMoeglich; onClicked: i.blick.vor() }
            Taster { zeichen: "aufwaerts"; hilfe: "Eine Ebene höher (Alt+↑)"; enabled: !!i.blick && i.blick.hochMoeglich; onClicked: i.blick.hoch() }
        }
        Pfadzeile {
            id: pfad
            blick: i.blick
            anchors { left: pfeile.right; leftMargin: 8; right: schalter.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
            onFertig: Qt.callLater(() => flaeche && flaeche.visible ? flaeche.forceActiveFocus() : i.forceActiveFocus())
            onMeldung: t => hinweis.zeige(t, false)
        }
        // Ordner zum Anklicken oder Pfad zum Tippen, als Dauerwahl
        Rectangle {
            id: schalter
            anchors { right: suche.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
            readonly property int voll: Math.max(132, 2 * Math.ceil(Math.max(mass0.implicitWidth, mass1.implicitWidth) + 22))       // in anderen Sprachen länger
            // Im schmalen Fenster geht der Ordnername vor; den Pfad gibt es dann mit Strg+L oder einem Klick in die Zeile.
            visible: weg.width - pfeile.width - suche.width - mehr.width - voll > 230
            width: visible ? voll : 0; height: 36; radius: F.klein + 2
            color: Qt.alpha(F.text, .08)
            T { id: mass0; visible: false; text: "Ordner"; font.weight: Font.DemiBold }
            T { id: mass1; visible: false; text: "Pfad"; font.weight: Font.DemiBold }
            Rectangle {
                x: D.werte.pfadzeile ? parent.width / 2 : 3; y: 3; width: parent.width / 2 - 3; height: parent.height - 6; radius: F.klein
                color: F.akzent
                Behavior on x { NumberAnimation { duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
                Schatten { ecke: F.klein; staerke: .7; tief: 1; lagen: 3 }
            }
            Repeater {
                model: ["Ordner", "Pfad"]
                Item {
                    required property string modelData
                    required property int index
                    readonly property bool an: D.werte.pfadzeile === (index === 1)
                    x: index * schalter.width / 2; width: schalter.width / 2; height: schalter.height
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: modelData
                    T { anchors.centerIn: parent; text: modelData; color: parent.an ? F.akzenttext : F.text; font.weight: parent.an ? Font.DemiBold : Font.Normal }
                    MouseArea { id: sm; anchors.fill: parent; hoverEnabled: true; onClicked: { D.setze("pfadzeile", index === 1); if (index === 1) pfad.tippe(); else i.fokus(); } }
                    Erklaerung { visible: sm.containsMouse; text: index ? "Immer den ganzen Pfad zeigen, zum Kopieren und Hineintippen" : "Die Ordner einzeln zeigen, zum Anklicken" }
                }
            }
        }
        Taster { id: mehr; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } zeichen: "mehr"; hilfe: "Mehr"; onClicked: { const p = mapToItem(null, 0, height + 5); karte.zeige(i.mehrmenue(), p.x, p.y); } }
        Feld {
            id: suche
            anchors { right: mehr.left; rightMargin: 6; verticalCenter: parent.verticalCenter }
            width: i.fenster && i.fenster.schmal ? 120 : 220; height: 36
            leftPadding: 36
            placeholderText: "Suchen"
            onTextEdited: i.blick.setzeSuche(text)
            Keys.onEscapePressed: { text = ""; i.blick.setzeSuche(""); i.fokus(); }
            Keys.onDownPressed: { i.fokus(); if (i.blick.fokus < 0) i.blick.waehle(0, "allein"); }
            Keys.onReturnPressed: { i.fokus(); if (i.blick.fokus < 0) i.blick.waehle(0, "allein"); }
            Z { x: 11; anchors.verticalCenter: parent.verticalCenter; zeichen: "lupe"; farbe: F.neben; width: 17; height: 17 }
            Erklaerung { visible: i.bastler && suche.hovered && !suche.activeFocus; text: "Auch: *.jpg   größe:>10mb   seit:7t   typ:bild   inhalt:Wort   re:Ausdruck" }
            Taster { visible: suche.text; anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter } hoehe: 26; zeichen: "zu"; onClicked: { suche.text = ""; i.blick.setzeSuche(""); i.fokus(); } }
            Connections { target: i.blick; function onOrtGeaendert() { suche.text = ""; } }
            Connections { target: i; function onBlickChanged() { suche.text = i.blick ? i.blick.suche : ""; } }
        }
    }

    // ---- Zeile 2: Werkzeuge
    Item {
        id: werkzeug
        anchors.top: weg.bottom
        visible: !i.nackt && (!i.start || flaechenkarte.zwei)       // auf der Startseite gibt es nichts zu bearbeiten
        width: parent.width; height: visible ? 46 : i.nackt ? 0 : 8
        Row {
            x: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 4
            Taster { id: neuk; zeichen: "plus"; wort: "Neu"; klappt: true; betont: true; enabled: i.darf && !i.start; onClicked: { const p = mapToItem(null, 0, height + 5); karte.zeige(i.neumenue(), p.x, p.y); } }
            Item { width: 8; height: 1 }
            // Nur was gerade geht, und mit Wort, solange Platz ist
            Taster { zeichen: "kopieren"; wort: i.breit ? "Kopieren" : ""; hilfe: "Kopieren (Strg+C)"; visible: i.uris.length > 0 && !i.blick.papierkorb; onClicked: D.kopiere(i.uris, false) }
            Taster { zeichen: "schere"; wort: i.breit ? "Ausschneiden" : ""; hilfe: "Ausschneiden (Strg+X)"; visible: i.uris.length > 0 && i.aendern; onClicked: D.kopiere(i.uris, true) }
            Taster { zeichen: "umbenennen"; wort: i.breit ? "Umbenennen" : ""; hilfe: "Umbenennen (F2)"; visible: i.uris.length > 0 && i.aendern; onClicked: i.benenne() }
            Taster { zeichen: "muell"; wort: i.breit ? "Löschen" : ""; hilfe: "In den Papierkorb (Entf)"; visible: i.uris.length > 0 && i.aendern; onClicked: i.loesche(false) }
            Taster { zeichen: "einfuegen"; wort: i.uris.length ? "" : "Einfügen"; hilfe: "Einfügen (Strg+V)"; visible: i.darf && D.einfuegbar && !i.start; onClicked: D.fuegeEin(i.blick) }
            Taster { zeichen: "widerruf"; wort: i.uris.length || !i.fenster || i.fenster.schmal ? "" : "Rückgängig"; hilfe: "Rückgängig: " + D.ruecknahme + " (Strg+Z)"; visible: D.ruecknahme !== ""; onClicked: D.nimmZurueck() }
            Item { width: 8; height: 1; visible: papierleer.visible || zurueckholen.visible }
            Taster { id: zurueckholen; visible: !!i.blick && i.blick.papierkorb; enabled: i.uris.length > 0; zeichen: "widerruf"; wort: "Zurückholen"; onClicked: D.holeZurueck(i.uris) }
            Taster { id: papierleer; visible: !!i.blick && i.blick.papierkorb; enabled: visible && i.blick.anzahl > 0; zeichen: "muell"; wort: "Papierkorb leeren"; onClicked: i.leere() }
        }
        Row {
            anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
            spacing: 4
            Taster { zeichen: "sortieren"; wort: i.fenster && i.fenster.schmal ? "" : "Sortieren"; klappt: true; hilfe: "Reihenfolge der Dateien"; onClicked: { const p = mapToItem(null, 0, height + 5); karte.zeige(i.sortiermenue(), p.x, p.y); } }
            Item { width: 4; height: 1 }
            Repeater {
                model: [["kacheln", "Kacheln (Strg+1)"], ["liste", "Liste (Strg+2)"], ["galerie", "Große Bilder (Strg+3)"]]
                Taster { required property var modelData; zeichen: modelData[0]; hilfe: modelData[1]; an: !!i.blick && i.blick.ansicht === modelData[0]; onClicked: i.blick.setzeAnsicht(modelData[0]) }
            }
            Item { width: 4; height: 1 }
            Taster { visible: !(i.fenster && i.fenster.width < (flaechenkarte.zwei || i.bastler && D.werte.elternspalten ? 1400 : 900)); zeichen: "seitenblick"; hilfe: "Vorschau an der Seite (Alt+P)"; an: D.werte.blick; onClicked: D.setze("blick", !D.werte.blick) }
        }
    }

    Seitenleiste {
        id: seite
        blick: i.blick
        fenster: i.fenster
        menue: karte
        inhalt: i
        visible: !i.nackt && !(i.fenster && i.fenster.width < (flaechenkarte.zwei ? 760 : 620))
        width: visible ? Math.max(170, Math.min(D.werte.leiste, 340)) : i.nackt ? 0 : 8
        anchors { top: werkzeug.bottom; bottom: fuss.top }
    }
    MouseArea {     // Breite der Seitenleiste
        anchors { left: seite.right; leftMargin: -3; top: seite.top; bottom: seite.bottom }
        width: 8; visible: seite.visible
        cursorShape: Qt.SplitHCursor
        onPositionChanged: m => { if (pressed) D.setze("leiste", Math.max(170, Math.min(340, Math.round(mapToItem(i, m.x, 0).x)))); }
    }

    // ---- Karte mit den Dateien
    Item {
        id: flaechenkarte
        anchors { left: seite.right; leftMargin: i.nackt ? i.rand : 4; top: werkzeug.bottom; bottom: fuss.top; right: blickfeld.left; rightMargin: i.nackt ? i.rand : blickfeld.visible ? 10 : 12 }
        readonly property bool zwei: !!i.fenster && i.fenster.geteilt
        readonly property int links: eltern.visible ? eltern.width + 8 : 0
        readonly property int oben: filter.visible ? filter.height + 8 : 0
        readonly property int hoch: height - oben - (zeile.visible ? zeile.height + 8 : 0)
        readonly property var blatt: i.fenster ? i.fenster.blatt : null
        readonly property var lage: blatt ? blatt.lege(links, oben, Math.max(1, width - links), Math.max(1, hoch)) : ({ felder: [], fugen: [] })
        Rectangle {
            id: filter
            property bool an: false
            visible: i.bastler && !i.nackt && !i.start && (an || !!i.blick && i.blick.filter !== "")
            width: parent.width; height: 44; radius: F.ecke; color: Qt.alpha(F.karte, .93); border.color: F.linie
            Feld {
                id: filterfeld
                x: 6; y: 5; width: parent.width - 48; placeholderText: "Diesen Ordner filtern, zum Beispiel *.pdf oder größe:>5mb"
                text: i.blick ? i.blick.filter : ""
                onTextEdited: i.blick.setzeFilter(text)
                Keys.onEscapePressed: filter.zu()
                Keys.onReturnPressed: i.fokus()
                Keys.onDownPressed: { i.fokus(); i.blick.waehle(0, "allein"); }
            }
            function zu() { an = false; i.blick.setzeFilter(""); i.fokus(); }
            Taster { anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } hoehe: 30; zeichen: "zu"; hilfe: "Filter schließen (Esc)"; onClicked: filter.zu() }
            Connections { target: i.blick; function onOrtGeaendert() { filter.an = false; } }
        }
        Elternspalten {
            id: eltern
            visible: i.bastler && D.werte.elternspalten && !flaechenkarte.zwei && !i.nackt && !i.start && i.blick.uri.startsWith("file:") && parent.width > 560
            y: parent.oben; height: parent.hoch; platz: parent.width * .45; width: Math.max(1, gezeigt.length) * breite
            blick: i.blick
        }
        Repeater {
            id: halben
            model: flaechenkarte.lage.felder.length
            onItemAdded: Qt.callLater(i.findeFlaeche)
            onItemRemoved: Qt.callLater(i.findeFlaeche)
            Halbe {
                required property int index
                readonly property var platz: flaechenkarte.lage.felder[index] || null
                inhalt: i
                feld: platz ? platz.feld : null
                onFeldChanged: Qt.callLater(i.findeFlaeche)
                x: platz ? platz.x : 0; y: platz ? platz.y : 0; width: platz ? platz.b : 1; height: platz ? platz.h : 1
            }
        }
        Repeater {      // Fugen: ziehen verteilt den Platz, ein Doppelklick macht beide Seiten wieder gleich groß
            model: flaechenkarte.lage.fugen.length
            Item {
                id: fuge
                required property int index
                readonly property var wo: flaechenkarte.lage.fugen[index] || null
                readonly property bool quer: !!wo && wo.paar === "rechts"
                x: wo ? wo.x : 0; y: wo ? wo.y : 0; width: wo ? wo.b : 0; height: wo ? wo.h : 0
                Rectangle { anchors.centerIn: parent; width: fuge.quer ? 3 : 44; height: fuge.quer ? 44 : 3; radius: 1.5; color: fm.containsMouse || fm.pressed ? F.akzent : Qt.alpha(F.text, .18) }
                MouseArea {
                    id: fm
                    anchors.fill: parent; hoverEnabled: true
                    cursorShape: fuge.quer ? Qt.SplitHCursor : Qt.SplitVCursor
                    onPositionChanged: m => {
                        if (!pressed) return;
                        const p = mapToItem(flaechenkarte, m.x, m.y);
                        flaechenkarte.blatt.schiebe(fuge.wo.weg, ((fuge.quer ? p.x : p.y) - 4 - fuge.wo.von) / fuge.wo.lang);
                    }
                    onDoubleClicked: flaechenkarte.blatt.schiebe(fuge.wo.weg, .5)
                }
            }
        }
        Befehlszeile {
            id: zeile
            visible: i.bastler && !i.nackt && D.werte.befehlszeile
            width: parent.width; anchors.bottom: parent.bottom
            blick: i.blick
            onFertig: i.fokus()
        }
    }
    Seitenblick {
        id: blickfeld
        visible: D.werte.blick && !i.nackt && !i.start && !(i.fenster && i.fenster.width < (flaechenkarte.zwei || i.bastler && D.werte.elternspalten ? 1400 : 900))
        width: visible ? 272 : 0
        anchors { right: parent.right; rightMargin: visible ? 12 : 0; top: werkzeug.bottom; bottom: fuss.top }
        blick: i.blick
        inhalt: i
    }

    // ---- Fußzeile
    Item {
        id: fuss
        anchors.bottom: parent.bottom
        width: parent.width; height: i.nackt ? i.rand : 34
        visible: !i.nackt
        T {
            visible: i.bastler && D.werte.git && !i.start && !!i.blick && i.blick.gitfremd !== ""
            x: stand.x + stand.width + 18; anchors.verticalCenter: parent.verticalCenter; text: "Git: diesem Ordner vertrauen?"; color: F.akzentwort; font.pixelSize: 13
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: i.frageGit() }
        }
        T { id: stand; x: 20; anchors.verticalCenter: parent.verticalCenter; text: i.start || !i.blick ? "" : (i.blick.sonderliste ? "Doppelte Dateien, Esc zeigt wieder den Ordner   ·   " : "") + i.blick.zeile + (i.blick.zweig ? "   ·   Zweig: " + i.blick.zweig : ""); color: F.neben; font.pixelSize: 13 }
        Row {
            visible: !!i.blick && i.blick.ansicht !== "liste" && !i.start
            anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
            spacing: 8
            Z { zeichen: "kacheln"; width: 13; height: 13; farbe: F.neben; anchors.verticalCenter: parent.verticalCenter }
            Regler {
                id: groesse
                anchors.verticalCenter: parent.verticalCenter
                                from: 48; to: 256; stepSize: 8
                enabled: !!i.blick && i.blick.ansicht === "kacheln"
                value: D.werte.groesse
                onMoved: D.setze("groesse", value)
                Accessible.name: "Größe der Kacheln"
            }
            Z { zeichen: "bild"; farbe: F.neben; anchors.verticalCenter: parent.verticalCenter }
        }
    }

    Auftraege { id: auftraege; anchors { right: parent.right; rightMargin: 24; bottom: fuss.top; bottomMargin: 12 } }
    Hinweis { id: hinweis; anchors { horizontalCenter: flaechenkarte.horizontalCenter; bottom: fuss.top; bottomMargin: 16 } }
    Menuekarte { id: karte }
    Befehle { id: befehle; i: i_ }
    Erweitert { id: erweitert; befehle: befehle_; onZu: i.fokus() }
    Befehlssuche { id: palette; befehle: befehle_; onZu: i.fokus() }
    Umbenenner { id: umbenenner; onZu: i.fokus() }
    Kasten { id: dialog; befehle: befehle_; onZu: i.fokus() }
    Schnellblick { id: schnell; inhalt: i; blick: i.blick }
    MouseArea {      // Sieht jeden Klick zuerst und lässt ihn durch: Er sagt, welches Feld gemeint ist. Werkzeuge und Seitenleiste meinen den Ordner, nicht das Terminal daneben.
        anchors.fill: parent; z: 50
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        onPressed: m => {
            m.accepted = false;
            const k = flaechenkarte, y = m.y + i.y, p = i.felderplaetze.find(p => m.x >= p.x && m.x < p.x + p.b && y >= p.y && y < p.y + p.h);
            if (p) i.fenster.nimmFeld(p.feld);
            else if (i.gastvorn && !i.nackt && !(m.x > k.x && m.x < k.x + k.width && m.y > k.y && m.y < k.y + k.height)) i.fenster.nimmFeld(i.blick);
        }
    }
    function schnellblick() { if (uris.length) schnell.oeffne(); }

    Connections {
        target: D
        enabled: !!i.fenster && (i.fenster.active || i.fenster.visible)
        function onMeldung(text, zurueck) { hinweis.zeige(text, zurueck); }
        function onAnmeldung(a) { if (i.fenster.active) dialog.anmeldung(a); }
    }
    Instantiator {
        model: befehle.alle
        Shortcut {
            required property var modelData
            sequences: befehle.tastenVon(modelData)
            enabled: (i.bastler || !modelData.nerd) && (!i.gastvorn || !!modelData.immer)        // vor einem Gast gibt es nur die Tasten für Reiter
            onActivated: if (befehle.geht(modelData)) modelData.tu()
        }
    }
}
