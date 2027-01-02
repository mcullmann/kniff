import QtQuick
import QtQuick.Layouts
import QtQuick.Window
import "anfang"

// „Erste Schritte“: Startseite nach dem Anmelden. Von dort zum Lehrgang für alle, die noch nie an einem Computer saßen
// (daten/anfang.json, Übungen in anfang/U….qml), zum Internetkurs (daten/internetkurs.json), zum KI-Führerschein (daten/kikurs.json), zu den Anleitungen (daten/anleitungen.json) und zum Wörterbuch.
// Lernt eine ganze Klasse an diesem Rechner, kommt vor allem anderen die Frage, wer da sitzt (schule.py).
Window {
    id: fenster
    title: "Erste Schritte"
    flags: Qt.Window
    color: Thema.grund
    minimumWidth: 600
    minimumHeight: 480
    onClosing: Widgets.verklinge(fenster, true)
    readonly property var daten: JSON.parse(Anfang.daten)
    readonly property var begriff: { const b = {}; for (const x of daten.begriffe) b[x.id] = x; return b; }
    readonly property var hefte: JSON.parse(Anfang.anleitungen)
    readonly property var liste: hefte.anleitungen.filter(a => !a.braucht || Werk.tasten[a.braucht])     // ohne Touchpad keine Gesten
    property string ansicht: "start"       // start, uebersicht, kapitel, geschafft, erfolge, urkunde, wer, klasse, woerter, anleitungen, anleitung
    property string gruppe: hefte.gruppen[0].id
    property int heft: 0
    property int kap: 0
    property int nr: 0
    readonly property var kapitel: daten.kapitel[kap]
    readonly property var blatt: ansicht === "kapitel" ? kapitel.seiten[nr] : null
    readonly property var lohn: JSON.parse(Anfang.belohnungen)
    readonly property var bilanz: JSON.parse(Anfang.bilanz)
    readonly property var getan: Anfang.fertig
    readonly property var frei: JSON.parse(Schule.offen)        // von der Lehrkraft freigegeben, null: alles
    readonly property var lernt: JSON.parse(Schule.wer)
    property string kurs: daten.kurse[0].id
    readonly property var reihe: daten.kapitel.map((k, i) => i).filter(i => daten.kapitel[i].kurs === kurs)
    function darf(i) { return frei === null || frei.includes(daten.kapitel[i].id); }
    readonly property int offenes: { const i = reihe.find(i => !getan.includes(daten.kapitel[i].id) && darf(i)); return i === undefined ? -1 : i; }
    readonly property int nummer: reihe.indexOf(kap) + 1
    property var neue: []                   // Abzeichen, die gerade dazugekommen sind
    property string urkundeKurs: ""
    property string urkundeWer: ""
    readonly property bool mehr: ansicht === "kapitel" && uebung.item !== null && uebung.item.mehr === true
    readonly property bool alles: reihe.every(i => getan.includes(daten.kapitel[i].id))
    readonly property string du: lernt.name || (Schule.an ? "" : K.nutzer.split(" ")[0])
    readonly property string zeigt: visible && blatt && blatt.zeige && !(uebung.item && uebung.item.fertig) ? blatt.zeige : ""
    onZeigtChanged: Anfang.zeige(zeigt)

    function oeffne(i, seite) {
        kap = i;
        kurs = daten.kapitel[i].kurs;
        nr = Math.max(0, Math.min(seite, daten.kapitel[i].seiten.length - 1));
        ansicht = "kapitel";
        Anfang.merkeOrt(kapitel.id, nr);
        blende();
    }
    function gehe(um) {
        if (um > 0 && mehr) { uebung.item.rolleWeiter(); return; }
        if (um > 0 && nr === kapitel.seiten.length - 1) {
            Anfang.geschafft(kapitel.id);
            neue = Anfang.neueAbzeichen();
            ansicht = "geschafft";
            blende();
        } else if (um < 0 && nr === 0) zurUebersicht();
        else oeffne(kap, nr + um);
    }
    function zurUebersicht() { gehezu("uebersicht"); }
    function gehezu(neu) {
        if (neu === "einrichten") { Anfang.einrichten(); return; }
        if (["netz", "ki"].includes(neu)) { kurs = neu; neu = "uebersicht"; }
        else if (neu === "neu") { kurs = "computer"; neu = "uebersicht"; }
        if (["uebersicht", "erfolge"].includes(neu) && Schule.an && !lernt.id) neu = "wer";
        if (neu === "klasse" && ansicht !== "urkunde") klasse.beginne();
        else if (ansicht === "klasse" && neu !== "urkunde") Schule.zu();
        ansicht = neu;
        blende();
    }
    function lies(i) {
        heft = i;
        gruppe = liste[i].gruppe;
        Anfang.merkeGelesen(liste[i].id);
        gehezu("anleitung");
    }
    function weiter() {
        const hier = reihe.find(i => daten.kapitel[i].id === Anfang.ortKapitel && !getan.includes(Anfang.ortKapitel) && darf(i));     // auch wer mitten im Kurs angefangen hat, kommt dorthin zurück
        if (hier !== undefined) oeffne(hier, Anfang.ortSeite);
        else if (offenes >= 0) oeffne(offenes, 0);
        else { const i = reihe.find(i => darf(i)); if (i !== undefined) oeffne(i, 0); }
    }
    function urkunde(welche, wessen) { urkundeKurs = welche; urkundeWer = wessen; gehezu("urkunde"); }
    function blende() {
        erscheine.restart();
        // Schreibübungen, Wörterbuch und Suche holen sich die Tastatur gleich danach selbst.
        if (ansicht === "start") startseite.waehle();
        else if (ansicht === "anleitung") anleitung.waehle();
        else if (ansicht === "uebersicht") rolle.waehle();
        else if (ansicht === "wer") wer.waehle();
        else if (ansicht === "klasse") klasse.waehle();
        else if (!["woerter", "anleitungen"].includes(ansicht) && !(blatt && selbst.includes(blatt.uebung))) (ansicht === "kapitel" ? vor : inhalt).forceActiveFocus();
    }
    readonly property var selbst: ["Schreiben", "Speichern", "Wahl", "Finger", "Text", "Kopieren", "Labyrinth", "Einordnen", "Klickfalle", "Ablauf", "Paare"]
    Connections { target: Anfang; function onBegonnen() { fenster.gehezu(Schule.an ? "wer" : "start"); } }
    Connections {
        target: Anfang
        function onGefuehrt(wohin, kennung) {
            const i = kennung === "" ? -1 : fenster.liste.findIndex(a => a.id === kennung);
            if (i >= 0) fenster.lies(i);
            else fenster.gehezu(wohin === "anleitung" ? "anleitungen" : wohin);
        }
    }
    Connections { target: Schule; function onGewaehlt() { fenster.gehezu("uebersicht"); } }
    onVisibleChanged: if (!visible) { ansicht = "start"; kurs = daten.kurse[0].id; Anfang.geschlossen(); }

    // ---- Kopf: wo bin ich, und wie groß ist die Schrift
    RowLayout {
        id: kopf
        x: 28; y: 18
        width: parent.width - 56
        spacing: 12
        Taster {
            readonly property string wohin: ({ kapitel: "uebersicht", geschafft: "uebersicht", anleitung: "anleitungen", start: "", erfolge: "uebersicht", urkunde: fenster.urkundeWer ? "klasse" : "erfolge" })[fenster.ansicht] ?? "start"
            visible: wohin !== ""
            bild: ["uebersicht", "anleitungen"].includes(wohin) ? "gitter" : "zurueck"; px: 16; padding: 8
            text: wohin === "start" ? "Startseite" : wohin === "uebersicht" ? "Übersicht" : wohin === "anleitungen" ? "Alle Anleitungen" : "Zurück"
            onClicked: fenster.gehezu(wohin)
        }
        Satz { Layout.fillWidth: true; px: 17; color: Thema.neben; elide: Text.ElideRight; wrapMode: Text.NoWrap
               text: fenster.ansicht === "kapitel" ? "Kapitel " + fenster.nummer + ": " + fenster.kapitel.name : "" }
        Tierbild { visible: fenster.lernt.id !== ""; Layout.preferredWidth: 38; Layout.preferredHeight: 38; tier: fenster.lernt.tier }
        Taster { visible: fenster.lernt.id !== ""; bild: "abmelden"; px: 16; padding: 8; text: "Ich höre auf"; onClicked: { Schule.abmelden(); fenster.gehezu("wer"); } }
        Taster { visible: Thema.mass < 1.25; bild: "text"; px: 16; padding: 8; text: Anfang.gross ? "Kleinere Schrift" : "Größere Schrift"; onClicked: Anfang.gross = !Anfang.gross }
    }

    Item {
        id: inhalt
        anchors { top: kopf.bottom; topMargin: 12; left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 28; rightMargin: 28; bottomMargin: 16 }
        NumberAnimation { id: erscheine; target: inhalt; property: "opacity"; from: 0; to: 1; duration: Thema.dauer; easing.type: Easing.InOutQuad }

        Startseite {
            id: startseite
            anchors.fill: parent
            visible: fenster.ansicht === "start"
            du: fenster.du
            kurse: fenster.bilanz.kurse
            anleitungen: fenster.liste.length
            onWahl: neu => fenster.gehezu(neu)
        }
        Loader {
            anchors.fill: parent
            active: fenster.ansicht === "anleitungen"
            sourceComponent: Anleitungen {
                liste: fenster.liste
                gruppen: fenster.hefte.gruppen
                gruppe: fenster.gruppe
                onGruppeGewaehlt: id => fenster.gruppe = id
                onWahl: id => fenster.lies(fenster.liste.findIndex(a => a.id === id))
            }
        }
        Anleitung {
            id: anleitung
            anchors.fill: parent
            visible: fenster.ansicht === "anleitung"
            a: fenster.liste[fenster.heft] || null
            letzte: fenster.heft >= fenster.liste.length - 1
            onWeiter: letzte ? fenster.gehezu("anleitungen") : fenster.lies(fenster.heft + 1)
        }

        // ---- Übersicht des Lehrgangs
        Lernkarte {
            id: rolle
            anchors.fill: parent
            visible: fenster.ansicht === "uebersicht"
            daten: fenster.daten
            lohn: fenster.lohn
            b: fenster.bilanz
            kurs: fenster.kurs
            offen: fenster.frei
            du: fenster.du
            angefangen: fenster.getan.length > 0 || Anfang.ortSeite > 0
            onNimm: i => fenster.oeffne(i, 0)
            onLos: fenster.weiter()
            onErfolge: fenster.gehezu("erfolge")
            onKursGewaehlt: id => fenster.kurs = id
            onEinrichten: Anfang.einrichten()
        }
        Loader {
            anchors.fill: parent
            active: fenster.ansicht === "erfolge"
            sourceComponent: Erfolge { daten: fenster.daten; lohn: fenster.lohn; b: fenster.bilanz; onUrkunde: k => fenster.urkunde(k, "") }
        }
        Urkundenblatt { anchors.fill: parent; visible: fenster.ansicht === "urkunde"; kurs: fenster.urkundeKurs; kennung: fenster.urkundeWer }
        WerBistDu { id: wer; anchors.fill: parent; visible: fenster.ansicht === "wer"; onVisibleChanged: neu = false; onLehrkraft: fenster.gehezu("klasse") }
        Klassenzimmer { id: klasse; anchors.fill: parent; visible: fenster.ansicht === "klasse"; daten: fenster.daten; onUrkunde: (k, w) => fenster.urkunde(k, w) }

        // ---- Eine Seite eines Kapitels
        Item {
            anchors.fill: parent
            visible: fenster.ansicht === "kapitel"
            Column {
                id: oben
                width: parent.width
                spacing: 6
                Satz { width: parent.width; px: 27; font.weight: Font.Bold; text: fenster.blatt ? fenster.blatt.titel : "" }
                Satz { visible: text !== ""; width: parent.width; px: 18; text: fenster.blatt && fenster.blatt.text ? Anfang.satz(fenster.blatt.text) : "" }
            }
            Loader {
                id: uebung
                anchors { top: oben.bottom; topMargin: 12; left: parent.left; right: parent.right; bottom: rat.visible ? rat.top : unten.top; bottomMargin: 10 }
                readonly property var b: fenster.blatt
                onBChanged: lade()
                Component.onCompleted: lade()
                function lade() {
                    if (!b) { source = ""; return; }
                    const datei = { dinge: "Dinge", knoepfe: "Fensterknoepfe", beispiele: "Beispiele", regeln: "Regeln", uebung: "U" + b.uebung }[b.art];
                    const was = b.art === "dinge" ? { dinge: b.dinge.map(d => fenster.begriff[d]) } : b.art === "uebung" ? Object.assign({ mit: b }, b.dinge ? { dinge: b.dinge.map(d => fenster.begriff[d]) } : {}) : b.zeilen ? { zeilen: b.zeilen } : {};
                    source = "";        // zwei Schreibübungen nacheinander sind dieselbe Datei
                    setSource("anfang/" + datei + ".qml", was);
                }
            }
            Satz {
                id: rat
                readonly property bool geschafft: uebung.item !== null && uebung.item.fertig === true
                onGeschafftChanged: if (geschafft) {
                    vor.forceActiveFocus();
                    Anfang.geloest(fenster.blatt.kennung);
                    if (fenster.blatt.quiz && uebung.item.fehler === 0) Anfang.quizGeschafft(fenster.kapitel.id);
                }
                readonly property string tipp: uebung.item && uebung.item.hinweis || ""
                anchors { left: parent.left; right: parent.right; bottom: unten.top; bottomMargin: 10 }
                visible: fenster.blatt !== null && fenster.blatt.art === "uebung"
                height: Math.max(implicitHeight, Math.round(font.pixelSize * 1.4))
                verticalAlignment: Text.AlignBottom
                px: 17
                font.weight: geschafft ? Font.Bold : Font.Normal
                color: geschafft ? Thema.akzent : Thema.text
                text: geschafft ? "Geschafft! " + (tipp || "Klick auf „Weiter“.") : tipp
            }
            RowLayout {
                id: unten
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                spacing: 12
                Taster { bild: "zurueck"; text: "Zurück"; onClicked: fenster.gehe(-1) }
                Item { Layout.fillWidth: true }
                Row {
                    spacing: 8
                    Accessible.role: Accessible.StaticText
                    Accessible.name: "Seite " + (fenster.nr + 1) + " von " + fenster.kapitel.seiten.length
                    Repeater {
                        model: fenster.kapitel.seiten.length
                        Rectangle {
                            required property int index
                            width: index === fenster.nr ? 24 : 9; height: 9; radius: 4.5
                            color: index <= fenster.nr ? Thema.akzent : Qt.alpha(Thema.text, .25)
                        }
                    }
                }
                Item { Layout.fillWidth: true }
                Taster { id: vor; betont: !rat.visible || rat.geschafft; bild: fenster.mehr ? "runter" : "vor"; text: rat.visible && !rat.geschafft ? "Auslassen" : fenster.mehr ? "Mehr" : "Weiter"; onClicked: fenster.gehe(1) }
            }
        }

        // ---- Kapitel geschafft
        Geschafft {
            anchors.fill: parent
            visible: fenster.ansicht === "geschafft"
            kapitel: fenster.kapitel
            sterne: fenster.bilanz.je[fenster.kapitel.id] || 0
            abzeichen: fenster.lohn.abzeichen.filter(a => fenster.neue.includes(a.id))
            alles: fenster.alles
            urkunde: fenster.alles && fenster.bilanz.urkunden.includes(fenster.kurs)
            danach: fenster.offenes >= 0 ? fenster.daten.kapitel[fenster.offenes].name : ""
            onPause: { Schule.abmelden(); fenster.close(); }
            onWeiter: fenster.oeffne(fenster.offenes, 0)
            onKarte: fenster.gehezu("uebersicht")
            onNochmal: seite => fenster.oeffne(fenster.kap, seite)
            onZurUrkunde: fenster.urkunde(fenster.kurs, "")
        }

        // ---- Wörterbuch
        Loader {
            anchors.fill: parent
            active: fenster.ansicht === "woerter"
            sourceComponent: Woerter { begriffe: fenster.daten.begriffe; gruppen: fenster.daten.gruppen }
        }
    }
}
