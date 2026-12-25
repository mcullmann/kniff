import QtQuick
import QtQuick.Controls.Basic

// Alles unter den Reitern: Werkzeuge, Seitenleiste, Dateien, Vorschau und Fußzeile.
Item {
    id: i
    property var fenster
    property var blick
    readonly property bool start: !!blick && blick.start && !blick.suche
    readonly property var gewaehlt: blick ? blick.gewaehlt : []
    readonly property var uris: blick ? blick.uris : []
    readonly property bool darf: !!blick && blick.schreibbar

    function fokus() { Qt.callLater(() => { if (!pfad.tippt) flaeche.forceActiveFocus(); }); }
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
        if (!uris.length || !darf && !blick.papierkorb) return;
        if (!endgueltig && !blick.papierkorb) { D.loesche(uris, false); return; }
        const u = uris;
        dialog.frage({ zeichen: "muell", titel: u.length === 1 ? "„" + gewaehlt[0].name + "“ endgültig löschen?" : u.length + " Elemente endgültig löschen?",
                       text: "Das lässt sich nicht rückgängig machen.", ja: "Endgültig löschen", rot: true, tu: () => D.loesche(u, true) });
    }
    function benenne() {
        if (!darf || !uris.length) return;
        if (uris.length === 1) { flaeche.benenne(blick.fokus); return; }
        const u = uris;
        dialog.frage({ zeichen: "umbenennen", titel: u.length + " Elemente umbenennen", text: "Kniff hängt an jeden Namen eine Nummer: Urlaub 1, Urlaub 2, …", feld: "Neuer Name", ja: "Umbenennen",
                       pruefe: t => D.benenneViele(blick, u, t) });
    }
    function eigenschaften() { if (uris.length) dialog.eigenschaften(uris[0]); else if (!start) dialog.eigenschaften(blick.uri); }
    function oeffnenMit(z) { dialog.programme(uris, z.mime, z.name); }

    // ---- Menüs
    function sortiermenue() {
        const s = D.werte;
        const spalten = [["name", "Name"], ["zeit", "Geändert"], ["umfang", "Größe"], ["typ", "Art"]];
        return spalten.map(x => ({ name: x[1], haken: s.spalte === x[0], tu: () => D.setze("spalte", x[0]) }))
            .concat([{ trenner: true }, { name: "Aufsteigend", haken: !s.absteigend, tu: () => D.setze("absteigend", false) }, { name: "Absteigend", haken: s.absteigend, tu: () => D.setze("absteigend", true) }]);
    }
    function neumenue() {
        return [{ name: "Ordner", zeichen: "neuordner", taste: "Strg+Umschalt+N", tu: () => D.neu(blick, "ordner", "") },
                { name: "Textdatei", zeichen: "neublatt", tu: () => D.neu(blick, "Neue Datei.txt", "") }]
            .concat(D.vorlagen.map(v => ({ name: v.name, zeichen: "blatt", tu: () => D.neu(blick, v.datei, v.pfad) })));
    }
    function mehrmenue() {
        return [{ name: "Alles auswählen", taste: "Strg+A", aus: start, tu: () => blick.waehleAlle() },
                { name: "Auswahl umkehren", aus: start, tu: () => blick.kehreUm() }, { trenner: true },
                { name: "Versteckte Dateien zeigen", taste: "Strg+H", haken: D.werte.versteckte, tu: () => D.setze("versteckte", !D.werte.versteckte) },
                { name: "Vorschau an der Seite", taste: "Alt+P", haken: D.werte.blick, tu: () => D.setze("blick", !D.werte.blick) }, { trenner: true },
                { name: D.ruecknahme ? "Rückgängig: " + D.ruecknahme : "Rückgängig", zeichen: "widerruf", taste: "Strg+Z", aus: !D.ruecknahme, tu: () => D.nimmZurueck() },
                { name: "Neues Fenster", zeichen: "fenster", taste: "Strg+N", tu: () => D.fensterFuer(blick.uri) },
                { name: "Terminal hier öffnen", zeichen: "code", aus: !blick.uri.startsWith("file:"), tu: () => D.terminal(blick.uri) },
                { name: "Tasten", zeichen: "tastatur", taste: "F1", tu: () => dialog.tasten() }];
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
                         { name: "Terminal hier öffnen", zeichen: "code", aus: !b.uri.startsWith("file:"), tu: () => D.terminal(b.uri) },
                         { name: "Eigenschaften", zeichen: "info", tu: eigenschaften }], x, y);
            return;
        }
        const ordner = gewaehlt.every(e => e.ordner), eins = n === 1;
        const progs = eins && !z.ordner ? D.programmeFuer(z.mime, false).slice(0, 6) : [];
        karte.zeige([
            { name: "Öffnen", zeichen: ordner ? "ordner" : "blatt", taste: "Eingabe", fett: true, tu: () => oeffne(false) },
            ordner ? { name: "In neuem Reiter öffnen", zeichen: "neureiter", tu: () => oeffne(true) } : null,
            ordner && eins ? { name: "In neuem Fenster öffnen", zeichen: "fenster", tu: () => D.fensterFuer(z.uri) } : null,
            eins && !ordner ? { name: "Öffnen mit", zeichen: "kacheln", unter: progs.map(p => ({ name: p.name, bild: D.symbol(p.bild), tu: () => D.oeffneMit(uris, p.id, z.mime, false) }))
                                .concat([{ trenner: true }, { name: "Anderes Programm …", zeichen: "lupe", tu: () => oeffnenMit(z) }]) } : null,
            b.suche ? { name: "Ordner dazu zeigen", zeichen: "ordner", tu: () => b.zeigeImOrdner(z.uri) } : null,
            { trenner: true },
            { name: "Ausschneiden", zeichen: "schere", taste: "Strg+X", aus: !darf, tu: () => D.kopiere(uris, true) },
            { name: "Kopieren", zeichen: "kopieren", taste: "Strg+C", tu: () => D.kopiere(uris, false) },
            { name: "Pfad kopieren", zeichen: "text", tu: () => D.kopiereText(uris.map(u => D.pfadVon(u)).join("\n")) },
            { trenner: true },
            { name: "Umbenennen", zeichen: "umbenennen", taste: "F2", aus: !darf, tu: benenne },
            z.gruppe === "archiv" && eins && D.packen ? { name: "Hier auspacken", zeichen: "archiv", aus: !darf, tu: () => D.archiv(uris, true) } : null,
            D.packen ? { name: "Einpacken …", zeichen: "paket", tu: () => D.archiv(uris, false) } : null,
            z.gruppe === "bild" && eins ? { name: "Als Hintergrundbild", zeichen: "bild", tu: () => D.alsHintergrund(z.uri) } : null,
            ordner && eins ? { name: D.werte.favoriten.includes(z.uri) ? "Kein Lieblingsordner mehr" : "Zu den Lieblingsordnern", zeichen: "stern", tu: () => D.favorit(z.uri, !D.werte.favoriten.includes(z.uri)) } : null,
            ordner ? { farben: f => D.faerbe(uris, f) } : null,
            { trenner: true },
            { name: "Löschen", zeichen: "muell", taste: "Entf", aus: !darf, rot: true, tu: () => loesche(false) },
            { name: "Eigenschaften", zeichen: "info", taste: "Alt+Eingabe", tu: eigenschaften }
        ], x, y);
    }
    function leere() {
        dialog.frage({ zeichen: "muell", titel: "Papierkorb leeren?", text: "Alles darin ist danach endgültig weg.", ja: "Papierkorb leeren", rot: true, tu: () => D.leerePapierkorb() });
    }

    // ---- Zeile 1: Weg und Suche
    Item {
        id: weg
        width: parent.width; height: 44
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
            onFertig: Qt.callLater(() => flaeche.visible ? flaeche.forceActiveFocus() : i.forceActiveFocus())
            onMeldung: t => hinweis.zeige(t, false)
        }
        // Ordner zum Anklicken oder Pfad zum Tippen, als Dauerwahl
        Rectangle {
            id: schalter
            anchors { right: suche.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
            width: 132; height: 36; radius: F.klein + 2
            color: Qt.alpha(F.text, .08)
            Rectangle {
                x: D.werte.pfadzeile ? parent.width / 2 : 3; y: 3; width: parent.width / 2 - 3; height: parent.height - 6; radius: F.klein
                color: F.akzent
                Behavior on x { NumberAnimation { duration: F.dauer; easing.type: Easing.OutCubic } }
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
        Feld {
            id: suche
            anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
            width: i.fenster && i.fenster.schmal ? 120 : 220; height: 36
            leftPadding: 36
            placeholderText: "Suchen"
            onTextEdited: i.blick.setzeSuche(text)
            Keys.onEscapePressed: { text = ""; i.blick.setzeSuche(""); i.fokus(); }
            Keys.onDownPressed: { i.fokus(); if (i.blick.fokus < 0) i.blick.waehle(0, "allein"); }
            Keys.onReturnPressed: { i.fokus(); if (i.blick.fokus < 0) i.blick.waehle(0, "allein"); }
            Z { x: 11; anchors.verticalCenter: parent.verticalCenter; zeichen: "lupe"; farbe: F.neben; width: 17; height: 17 }
            Taster { visible: suche.text; anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter } hoehe: 26; zeichen: "zu"; onClicked: { suche.text = ""; i.blick.setzeSuche(""); i.fokus(); } }
            Connections { target: i.blick; function onOrtGeaendert() { suche.text = ""; } }
            Connections { target: i; function onBlickChanged() { suche.text = i.blick ? i.blick.suche : ""; } }
        }
    }

    // ---- Zeile 2: Werkzeuge
    Item {
        id: werkzeug
        anchors.top: weg.bottom
        width: parent.width; height: 46
        Row {
            x: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 3
            Taster { id: neuk; zeichen: "plus"; wort: "Neu"; klappt: true; betont: true; enabled: i.darf && !i.start; onClicked: { const p = mapToItem(null, 0, height + 5); karte.zeige(i.neumenue(), p.x, p.y); } }
            Item { width: 8; height: 1 }
            Taster { zeichen: "schere"; hilfe: "Ausschneiden (Strg+X)"; enabled: i.uris.length > 0 && i.darf; onClicked: D.kopiere(i.uris, true) }
            Taster { zeichen: "kopieren"; hilfe: "Kopieren (Strg+C)"; enabled: i.uris.length > 0; onClicked: D.kopiere(i.uris, false) }
            Taster { zeichen: "einfuegen"; hilfe: "Einfügen (Strg+V)"; enabled: i.darf && D.einfuegbar; onClicked: D.fuegeEin(i.blick) }
            Taster { zeichen: "umbenennen"; hilfe: "Umbenennen (F2)"; enabled: i.uris.length > 0 && i.darf; onClicked: i.benenne() }
            Taster { zeichen: "muell"; hilfe: "In den Papierkorb (Entf)"; enabled: i.uris.length > 0 && (i.darf || i.blick.papierkorb); onClicked: i.loesche(false) }
            Taster { zeichen: "widerruf"; hilfe: "Rückgängig: " + D.ruecknahme + " (Strg+Z)"; visible: D.ruecknahme !== ""; onClicked: D.nimmZurueck() }
            Item { width: 8; height: 1; visible: papierleer.visible || zurueckholen.visible }
            Taster { id: zurueckholen; visible: !!i.blick && i.blick.papierkorb; enabled: i.uris.length > 0; zeichen: "widerruf"; wort: "Zurückholen"; onClicked: D.holeZurueck(i.uris) }
            Taster { id: papierleer; visible: !!i.blick && i.blick.papierkorb; enabled: visible && i.blick.anzahl > 0; zeichen: "muell"; wort: "Papierkorb leeren"; onClicked: i.leere() }
        }
        Row {
            anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
            spacing: 3
            Taster { zeichen: "sortieren"; wort: i.fenster && i.fenster.schmal ? "" : "Sortieren"; klappt: true; hilfe: "Reihenfolge der Dateien"; onClicked: { const p = mapToItem(null, 0, height + 5); karte.zeige(i.sortiermenue(), p.x, p.y); } }
            Item { width: 4; height: 1 }
            Repeater {
                model: [["kacheln", "Kacheln (Strg+1)"], ["liste", "Liste (Strg+2)"], ["galerie", "Große Bilder (Strg+3)"]]
                Taster { required property var modelData; zeichen: modelData[0]; hilfe: modelData[1]; an: D.werte.ansicht === modelData[0]; onClicked: D.setze("ansicht", modelData[0]) }
            }
            Item { width: 4; height: 1 }
            Taster { zeichen: "seitenblick"; hilfe: "Vorschau an der Seite (Alt+P)"; an: D.werte.blick; onClicked: D.setze("blick", !D.werte.blick) }
            Taster { zeichen: "mehr"; hilfe: "Mehr"; onClicked: { const p = mapToItem(null, 0, height + 5); karte.zeige(i.mehrmenue(), p.x, p.y); } }
        }
    }

    Seitenleiste {
        id: seite
        blick: i.blick
        fenster: i.fenster
        menue: karte
        visible: !(i.fenster && i.fenster.width < 620)
        width: visible ? Math.max(170, Math.min(D.werte.leiste, 340)) : 8
        anchors { top: werkzeug.bottom; bottom: fuss.top }
    }
    MouseArea {     // Breite der Seitenleiste
        anchors { left: seite.right; leftMargin: -3; top: seite.top; bottom: seite.bottom }
        width: 8; visible: seite.visible
        cursorShape: Qt.SplitHCursor
        onPositionChanged: m => { if (pressed) D.setze("leiste", Math.max(170, Math.min(340, Math.round(mapToItem(i, m.x, 0).x)))); }
    }

    // ---- Karte mit den Dateien
    Rectangle {
        id: flaechenkarte
        anchors { left: seite.right; leftMargin: 4; top: werkzeug.bottom; bottom: fuss.top; right: blickfeld.left; rightMargin: blickfeld.visible ? 10 : 12 }
        radius: F.ecke
        color: Qt.alpha(F.karte, .93)
        border.color: Qt.alpha(F.linie, .9)
        Schatten { ecke: F.ecke; lagen: 7; tief: 3; staerke: .8 }
        Startseite {
            anchors { fill: parent; margins: 1 }
            visible: i.start
            blick: i.blick
            fenster: i.fenster
        }
        Flaeche {
            id: flaeche
            anchors { fill: parent; margins: 1 }
            visible: !i.start
            inhalt: i
            blick: i.blick
        }
    }
    Seitenblick {
        id: blickfeld
        visible: D.werte.blick && !i.start && !(i.fenster && i.fenster.width < 900)
        width: visible ? 272 : 0
        anchors { right: parent.right; rightMargin: visible ? 12 : 0; top: werkzeug.bottom; bottom: fuss.top }
        blick: i.blick
        inhalt: i
    }

    // ---- Fußzeile
    Item {
        id: fuss
        anchors.bottom: parent.bottom
        width: parent.width; height: 34
        T { x: 20; anchors.verticalCenter: parent.verticalCenter; text: i.start || !i.blick ? "" : i.blick.zeile; color: F.neben; font.pixelSize: 12 }
        Row {
            visible: D.werte.ansicht !== "liste" && !i.start
            anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter }
            spacing: 8
            Z { zeichen: "kacheln"; width: 13; height: 13; farbe: F.neben; anchors.verticalCenter: parent.verticalCenter }
            Slider {
                id: groesse
                anchors.verticalCenter: parent.verticalCenter
                width: 120; height: 20; focusPolicy: Qt.NoFocus
                from: 48; to: 256; stepSize: 8
                enabled: D.werte.ansicht === "kacheln"
                opacity: enabled ? 1 : .4
                value: D.werte.groesse
                onMoved: D.setze("groesse", value)
                Accessible.name: "Größe der Kacheln"
                background: Rectangle { y: 8; width: parent.width; height: 4; radius: 2; color: Qt.alpha(F.text, .16); Rectangle { width: groesse.visualPosition * parent.width; height: 4; radius: 2; color: F.akzent } }
                handle: Rectangle { x: groesse.visualPosition * (groesse.width - width); y: 2; width: 16; height: 16; radius: 8; color: F.akzent; border { width: 3; color: F.karte } Schatten { ecke: 8; lagen: 3; tief: 1 } }
            }
            Z { zeichen: "bild"; farbe: F.neben; anchors.verticalCenter: parent.verticalCenter }
        }
    }

    Auftraege { id: auftraege; anchors { right: parent.right; rightMargin: 24; bottom: fuss.top; bottomMargin: 14 } }
    Hinweis { id: hinweis; anchors { horizontalCenter: flaechenkarte.horizontalCenter; bottom: fuss.top; bottomMargin: 16 } }
    Menuekarte { id: karte }
    Kasten { id: dialog; onZu: i.fokus() }
    Schnellblick { id: schnell; inhalt: i; blick: i.blick }
    function schnellblick() { if (uris.length) schnell.oeffne(); }

    Connections {
        target: D
        enabled: !!i.fenster && (i.fenster.active || i.fenster.visible)
        function onMeldung(text, zurueck) { hinweis.zeige(text, zurueck); }
        function onAnmeldung(a) { if (i.fenster.active) dialog.anmeldung(a); }
    }
    Shortcut { sequence: "F1"; onActivated: dialog.tasten() }
    Shortcut { sequence: "Ctrl+Shift+N"; onActivated: if (i.darf) D.neu(i.blick, "ordner", "") }
}
