import QtQuick
import QtQuick.Layouts
import "Haus.js" as H

// „Mein Zuhause“: Kacheln nach Räumen, ein Klick schaltet, der Pfeil zeigt alles. Verbindung und Daten: haus.py und hausdienst.py.
ColumnLayout {
    id: zuhause
    required property var karte
    readonly property var lage: JSON.parse(Haus.lage)
    readonly property bool verbunden: lage.adresse !== ""
    readonly property var liste: JSON.parse(Haus.liste)
    readonly property var raeume: JSON.parse(Haus.raeume)
    readonly property bool da: liste.length > 0
    readonly property var nach: { const m = {}; liste.forEach(x => m[x.id] = x); return m; }
    readonly property bool allein: karte.o.geraet !== ""
    readonly property string titel: allein ? (nach[karte.o.geraet] ? nach[karte.o.geraet].name : "Mein Zuhause") : offen !== "" && da ? "" : "Mein Zuhause"
    readonly property bool eigeneFehler: true
    readonly property string ich: karte.kennung + "/" + Math.random()

    property string offen: ""               // dieses Gerät ist aufgeklappt
    property bool feinOffen: false
    property string raum: karte.o.raum      // leer: Favoriten, "*": alles
    property string gesucht: ""
    property bool alleRaeume: false
    property int mehr: 0
    property string fehler: ""
    onOffenChanged: feinOffen = false
    onRaumChanged: { mehr = 0; if (raum !== karte.o.raum) karte.setze("raum", raum); }

    // ---- Favoriten: Solange niemand etwas gewählt hat, sucht Rastona etwas aus.
    readonly property bool eigene: karte.o.liste.length > 0
    readonly property var favoriten: eigene ? karte.o.liste.map(x => x.id) : raeume.vorschlag || []
    function istFavorit(id) { return favoriten.includes(id); }
    function favorit(id) { karte.setze("liste", (istFavorit(id) ? favoriten.filter(x => x !== id) : favoriten.concat([id])).map(x => ({ id: x }))); }

    readonly property var raumliste: raeume.raeume || []
    readonly property var hier: raumliste.find(r => r.id === raum) || null
    readonly property var kameras: raeume.kameras || []
    readonly property bool nurKameras: raum === "*kameras" && !allein && offen === ""
    // Höchstens vier Kameras laufen zugleich; den Rest hält der Dienst mit Standbildern aktuell.
    readonly property string live: JSON.stringify(!karte.o.live || karte.einstellen && !allein ? [] : nurKameras ? JSON.parse(sichtbar).slice(0, 4) : geraet.startsWith("camera.") ? [geraet] : [])
    readonly property string eilig: JSON.stringify(geraet !== "" ? [geraet] : nurKameras ? JSON.parse(sichtbar) : [])
    function melde() { Haus.schaue(ich, schaut, eilig, live); }
    readonly property var passend: {
        if (!da) return [];
        if (raum === "") return favoriten;
        if (raum === "*kameras") return kameras;
        const t = gesucht.trim().toLowerCase();
        if (raum === "*") return liste.filter(x => t === "" ? x.gut || karte.o.alles : t.split(/\s+/).every(w => x.name.toLowerCase().includes(w) || x.id.includes(w) || (raumliste.find(r => r.id === x.raum) || { name: "" }).name.toLowerCase().includes(w))).map(x => x.id);
        return liste.filter(x => x.raum === raum && (x.gut || karte.o.alles)).map(x => x.id);
    }
    readonly property int hoechstens: (karte.viel ? 60 : karte.o.anzahl) + mehr
    // Als Text verglichen: Ändert sich an der Auswahl nichts, bleiben die Kacheln stehen.
    readonly property string sichtbar: JSON.stringify(allein || offen !== "" ? [] : passend.slice(0, hoechstens))
    readonly property string geraet: allein ? karte.o.geraet : offen
    readonly property QtObject gross: geraet !== "" ? Haus.ding(geraet) : null
    readonly property var grossD: gross && gross.json !== "" ? JSON.parse(gross.json) : null
    readonly property string schaut: JSON.stringify(!karte.einstellen || allein ? JSON.parse(sichtbar).concat(geraet !== "" ? [geraet] : [], grossD ? grossD.teile : [], grossD && feinOffen ? grossD.fein : [], grossD && grossD.sauger && grossD.sauger.karte !== "" ? [grossD.sauger.karte] : []) : [])
    onSchautChanged: melde()
    onLiveChanged: melde()
    onEiligChanged: melde()
    Component.onCompleted: { Haus.jetzt(); melde(); }
    Component.onDestruction: Haus.schaue(ich, "[]", "[]", "[]")

    // was: [Bereich, Aktion, Name der Angabe, feste Angaben]
    function ruf(id, was, wert) {
        const daten = Object.assign({}, was[3]);
        if (was[2] !== "" && wert !== null) daten[was[2]] = wert;
        fehler = "";
        Haus.ruf(id, was[0], was[1], JSON.stringify(daten));
    }
    Connections { target: Haus; function onGetan(id, text) { if (text !== "" && JSON.parse(zuhause.schaut).includes(id)) { zuhause.fehler = text; fehleruhr.restart(); } } }
    Timer { id: fehleruhr; interval: 8000; onTriggered: zuhause.fehler = "" }
    spacing: 8

    // ---- Noch keine Verbindung oder gerade keine
    Loader { Layout.fillWidth: true; active: !zuhause.verbunden; visible: active; sourceComponent: HausVerbinden { feld: zuhause } }
    ColumnLayout {
        visible: zuhause.verbunden && !zuhause.karte.einstellen && !["an", "sucht"].includes(zuhause.lage.lage)
        spacing: 6
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: zuhause.lage.lage === "fremd" ? "Du bist in einem anderen Netz als sonst, und deine Verbindung zu Home Assistant ist nicht verschlüsselt. Verbinde dich hier nur, wenn es dein Zuhause ist oder du diesem Netz ganz vertraust."
                : zuhause.lage.lage === "anmelden" ? "Home Assistant kennt diesen Rechner nicht mehr. Bitte melde dich noch einmal an."
                : zuhause.lage.lage === "zu" ? "Der Schlüsselbund mit deinem Zugang ist abgeschlossen."
                : zuhause.lage.text !== "" ? zuhause.lage.text : "Verbinde …"
        }
        Knopf { visible: zuhause.lage.lage === "fremd"; betont: true; padding: 6; text: "Ja, hier verbinden"; onClicked: Haus.hierAuch() }
        Knopf { visible: zuhause.lage.lage === "zu"; betont: true; padding: 6; text: "Aufschließen"; onClicked: Haus.schliesseAuf() }
        Knopf { visible: zuhause.lage.lage === "aus" && zuhause.lage.text !== ""; padding: 6; text: "Noch einmal versuchen"; onClicked: Haus.jetzt() }
        Knopf { visible: zuhause.lage.lage === "anmelden" && !zuhause.lage.meldet; betont: true; padding: 6; text: "Neu anmelden"; onClicked: Haus.verbinde(zuhause.lage.adresse, "") }
        Schrift { visible: zuhause.lage.meldet; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Dein Browser zeigt jetzt die Anmeldung von Home Assistant." }
    }
    Schrift { visible: zuhause.verbunden && !zuhause.da && zuhause.lage.lage === "sucht" && !zuhause.karte.einstellen; text: "Verbinde …"; color: Thema.neben }

    // ---- Räume
    Flow {
        visible: zuhause.da && !zuhause.allein && zuhause.offen === "" && !zuhause.karte.einstellen
        Layout.fillWidth: true
        spacing: 6
        HausMarke { bild: "sternvoll"; text: "Favoriten"; gewaehlt: zuhause.raum === ""; onClicked: zuhause.raum = "" }
        Repeater {
            model: zuhause.raumliste.filter((r, i) => zuhause.alleRaeume || zuhause.raumliste.length <= 7 || i < 6 || r.id === zuhause.raum)
            HausMarke { required property var modelData; text: modelData.name; gewaehlt: zuhause.raum === modelData.id; onClicked: zuhause.raum = modelData.id }
        }
        HausMarke { visible: zuhause.raumliste.length > 7; text: zuhause.alleRaeume ? "Weniger" : "Weitere Räume"; bild: zuhause.alleRaeume ? "hoch" : "runter"; onClicked: zuhause.alleRaeume = !zuhause.alleRaeume }
        HausMarke { visible: zuhause.kameras.length > 0; bild: "kamera"; text: "Kameras"; gewaehlt: zuhause.raum === "*kameras"; onClicked: zuhause.raum = "*kameras" }
        HausMarke { bild: "lupe"; text: "Alles"; gewaehlt: zuhause.raum === "*"; onClicked: zuhause.raum = "*" }
    }
    Eingabe { visible: zuhause.da && zuhause.raum === "*" && !zuhause.allein && zuhause.offen === "" && !zuhause.karte.einstellen; Layout.fillWidth: true; placeholderText: "Suche nach Name oder Raum"; Accessible.name: placeholderText; onTextChanged: { zuhause.gesucht = text; zuhause.mehr = 0; } }
    RowLayout {
        visible: zuhause.hier !== null && !zuhause.allein && zuhause.offen === "" && !zuhause.karte.einstellen && (kurz.text !== "" || lichtaus.visible)
        spacing: 8
        Schrift {
            id: kurz
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: 13
            color: zuhause.karte.neben
            readonly property var r: zuhause.hier || ({ grad: "", an: 0, offen: 0 })
            text: [r.grad, r.an === 1 ? "1 Licht an" : r.an > 1 ? r.an + " Lichter an" : "", r.offen === 1 ? "1 Fenster oder Tür offen" : r.offen > 1 ? r.offen + " Fenster oder Türen offen" : ""].filter(t => t !== "").join(" · ")
        }
        Knopf { id: lichtaus; visible: zuhause.hier !== null && zuhause.hier.an > 0; padding: 5; bild: "aus"; text: "Licht aus"; onClicked: Haus.rufRaum(zuhause.raum, "light", "turn_off") }
    }
    WidgetTipp { kennung: "widget-haus"; passt: zuhause.da && zuhause.raum === "" && !zuhause.eigene && !zuhause.allein && zuhause.offen === "" && !zuhause.karte.einstellen; farbe: zuhause.karte.text; text: "Diese Geräte hat Rastona ausgesucht. Mit dem Pfeil an einer Kachel öffnest du alles dazu, dort wählst du auch deine Favoriten." }

    // ---- Kacheln
    // Lage selbst gerechnet: Ein Grid, dessen Kacheln sich nach seiner Breite richten, ordnet sich in Layouts endlos neu.
    Item {
        id: gitter
        readonly property int hoch: 58
        readonly property real spacing: 8
        visible: zuhause.da && !zuhause.allein && zuhause.offen === "" && !zuhause.karte.einstellen && !zuhause.nurKameras
        Layout.fillWidth: true
        implicitHeight: Math.ceil(kacheln.count / columns) * (hoch + spacing) - spacing
        readonly property int columns: zuhause.karte.schreibtisch && zuhause.karte.o.kbreite ? Math.max(zuhause.karte.o.spalten, Math.floor((zuhause.width + 8) / 220)) : zuhause.karte.o.spalten
        opacity: zuhause.lage.lage === "an" ? 1 : .5
        Repeater {
            id: kacheln
            model: zuhause.nurKameras ? [] : JSON.parse(zuhause.sichtbar)
            HausKachel {
                required property string modelData
                required property int index
                kennung: modelData
                feld: zuhause
                x: index % gitter.columns * (width + gitter.spacing)
                y: Math.floor(index / gitter.columns) * (gitter.hoch + gitter.spacing)
                height: gitter.hoch
                width: Math.max(1, Math.floor((gitter.width - gitter.spacing * (gitter.columns - 1)) / gitter.columns))
                onMehr: zuhause.offen = kennung
            }
        }
    }
    Item {
        id: wand
        readonly property int spalten: Math.max(1, Math.min(kamerabilder.count, Math.floor((width + 8) / 300)))
        readonly property int breit: Math.floor((width - (spalten - 1) * 8) / spalten)
        readonly property int hoch: Math.round(breit * 9 / 16)
        visible: zuhause.da && zuhause.nurKameras && !zuhause.karte.einstellen
        Layout.fillWidth: true
        implicitHeight: Math.ceil(kamerabilder.count / spalten) * (hoch + 8) - 8
        opacity: zuhause.lage.lage === "an" ? 1 : .5
        Repeater {
            id: kamerabilder
            model: zuhause.nurKameras ? JSON.parse(zuhause.sichtbar) : []
            HausKamera {
                required property string modelData
                required property int index
                klein: true
                ding: Haus.ding(modelData)
                x: index % wand.spalten * (wand.breit + 8); y: Math.floor(index / wand.spalten) * (wand.hoch + 8)
                width: wand.breit; height: wand.hoch
                onGeklickt: zuhause.offen = modelData
            }
        }
    }
    Schrift { visible: gitter.visible && !zuhause.passend.length; Layout.fillWidth: true; wrapMode: Text.Wrap; color: zuhause.karte.neben; text: zuhause.raum === "" ? "Hier stehen deine Favoriten." : "Dazu gibt es nichts." }
    Knopf { visible: (gitter.visible || wand.visible) && zuhause.passend.length > zuhause.hoechstens; padding: 5; text: "Mehr zeigen"; onClicked: zuhause.mehr += 12 }

    Loader { Layout.fillWidth: true; active: zuhause.da && zuhause.geraet !== "" && !zuhause.karte.einstellen; visible: active; opacity: zuhause.lage.lage === "an" ? 1 : .5; sourceComponent: HausGeraet { kennung: zuhause.geraet; feld: zuhause; allein: zuhause.allein } }
    Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: "#e0533d"; text: zuhause.fehler }

    // ---- Einstellen
    ColumnLayout {
        visible: zuhause.karte.einstellen && zuhause.verbunden
        spacing: 8
        RowLayout {
            Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Verbunden mit " + (zuhause.lage.name || "Home Assistant") + " (" + zuhause.lage.adresse + ")" }
            Knopf { padding: 5; text: "Öffnen"; onClicked: Haus.oeffne("/") }
        }
        Schrift {
            visible: /^http:/.test(zuhause.lage.adresse) && !/^http:\/\/(localhost|127\.)/.test(zuhause.lage.adresse)
            Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben
            text: "Diese Verbindung ist nicht verschlüsselt. Rastona nutzt sie nur bei dir zuhause. Wer dein WLAN täuschend echt nachmacht, könnte trotzdem mitlesen. Sicherer ist eine Adresse, die mit https:// anfängt."
        }
        Schrift { visible: favliste.visible; text: "Favoriten ordnen"; font.weight: Font.DemiBold; font.pixelSize: 13 }
        Sortierliste {
            id: favliste
            visible: zuhause.eigene && !zuhause.allein
            werte: zuhause.eigene ? zuhause.favoriten : []
            zeile: RowLayout {
                Schrift { Layout.fillWidth: true; text: zuhause.nach[daten] ? zuhause.nach[daten].name : daten; font.pixelSize: 13; elide: Text.ElideRight }
                Bildknopf { bild: "zu"; groesse: 12; padding: 5; text: "Entfernen"; onClicked: zuhause.favorit(daten) }
            }
            onGeordnet: neu => zuhause.karte.setze("liste", neu.map(x => ({ id: x })))
        }
        Loader { Layout.fillWidth: true; active: zuhause.karte.einstellen && zuhause.verbunden; sourceComponent: HausRechner {} }
        RowLayout {
            Schrift { Layout.fillWidth: true; text: "Verbindung trennen"; font.pixelSize: 13 }
            Sicher { text: "Trennen"; onJa: Haus.trenne() }
        }
    }
}
