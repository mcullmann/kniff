import QtQuick
import QtQuick.Layouts
import QtQuick.Window
import "anfang"

// „Erste Schritte“: Startseite nach dem Anmelden. Von dort zum Lehrgang für alle, die noch nie an einem Computer saßen
// (daten/anfang.json, Übungen in anfang/U….qml), zu den Anleitungen (daten/anleitungen.json) und zum Wörterbuch.
Window {
    id: fenster
    title: "Erste Schritte"
    flags: Qt.Window
    color: Thema.grund
    minimumWidth: 640
    minimumHeight: 480
    readonly property var daten: JSON.parse(Anfang.daten)
    readonly property var begriff: { const b = {}; for (const x of daten.begriffe) b[x.id] = x; return b; }
    readonly property var hefte: JSON.parse(Anfang.anleitungen)
    readonly property var liste: hefte.anleitungen.filter(a => !a.braucht || Werk.tasten[a.braucht])     // ohne Touchpad keine Gesten
    property string ansicht: "start"       // start, uebersicht, kapitel, geschafft, woerter, anleitungen, anleitung
    property string gruppe: hefte.gruppen[0].id
    property int heft: 0
    property int kap: 0
    property int nr: 0
    readonly property var kapitel: daten.kapitel[kap]
    readonly property var blatt: ansicht === "kapitel" ? kapitel.seiten[nr] : null
    readonly property var getan: Anfang.fertig
    readonly property int offenes: Math.max(0, daten.kapitel.findIndex(k => !getan.includes(k.id)))
    readonly property bool mehr: ansicht === "kapitel" && uebung.item !== null && uebung.item.mehr === true
    readonly property bool alles: daten.kapitel.every(k => getan.includes(k.id))
    readonly property string du: K.nutzer.split(" ")[0]
    readonly property string zeigt: visible && blatt && blatt.zeige && !(uebung.item && uebung.item.fertig) ? blatt.zeige : ""
    onZeigtChanged: Anfang.zeige(zeigt)

    function oeffne(i, seite) {
        kap = i;
        nr = Math.max(0, Math.min(seite, daten.kapitel[i].seiten.length - 1));
        ansicht = "kapitel";
        Anfang.merkeOrt(kapitel.id, nr);
        blende();
    }
    function gehe(um) {
        if (um > 0 && mehr) { uebung.item.rolleWeiter(); return; }
        if (um > 0 && nr === kapitel.seiten.length - 1) {
            Anfang.geschafft(kapitel.id);
            ansicht = "geschafft";
            blende();
        } else if (um < 0 && nr === 0) zurUebersicht();
        else oeffne(kap, nr + um);
    }
    function zurUebersicht() { gehezu("uebersicht"); }
    function gehezu(neu) {
        if (neu === "einrichten") { Anfang.einrichten(); return; }
        ansicht = neu;
        blende();
    }
    function lies(i) {
        heft = i;
        gruppe = liste[i].gruppe;
        Anfang.merkeGelesen(liste[i].id);
        gehezu("anleitung");
    }
    function weiter() { if (alles) oeffne(0, 0); else oeffne(offenes, daten.kapitel[offenes].id === Anfang.ortKapitel ? Anfang.ortSeite : 0); }
    function blende() {
        erscheine.restart();
        // Schreibübungen, Wörterbuch und Suche holen sich die Tastatur gleich danach selbst.
        if (ansicht === "start") startseite.waehle();
        else if (ansicht === "anleitung") anleitung.waehle();
        else if (ansicht === "uebersicht") los.forceActiveFocus();
        else if (!["woerter", "anleitungen"].includes(ansicht) && !(blatt && ["Schreiben", "Speichern"].includes(blatt.uebung))) (ansicht === "kapitel" ? vor : inhalt).forceActiveFocus();
    }
    Connections { target: Anfang; function onBegonnen() { fenster.gehezu("start"); } }
    onVisibleChanged: if (!visible) { ansicht = "start"; Anfang.geschlossen(); }

    // ---- Kopf: wo bin ich, und wie groß ist die Schrift
    RowLayout {
        id: kopf
        x: 28; y: 18
        width: parent.width - 56
        spacing: 12
        Taster {
            readonly property string wohin: ({ kapitel: "uebersicht", geschafft: "uebersicht", anleitung: "anleitungen", start: "" })[fenster.ansicht] ?? "start"
            visible: wohin !== ""
            bild: wohin === "start" ? "zurueck" : "gitter"; px: 16; padding: 9
            text: wohin === "start" ? "Startseite" : wohin === "uebersicht" ? "Übersicht" : "Alle Anleitungen"
            onClicked: fenster.gehezu(wohin)
        }
        Satz { Layout.fillWidth: true; px: 17; color: Thema.neben; elide: Text.ElideRight; wrapMode: Text.NoWrap
               text: fenster.ansicht === "kapitel" ? "Kapitel " + (fenster.kap + 1) + ": " + fenster.kapitel.name : "" }
        Taster { bild: "text"; px: 16; padding: 9; text: Anfang.gross ? "Kleinere Schrift" : "Größere Schrift"; onClicked: Anfang.gross = !Anfang.gross }
    }

    Item {
        id: inhalt
        anchors { top: kopf.bottom; topMargin: 12; left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 28; rightMargin: 28; bottomMargin: 18 }
        NumberAnimation { id: erscheine; target: inhalt; property: "opacity"; from: 0; to: 1; duration: Thema.dauer }

        Startseite {
            id: startseite
            anchors.fill: parent
            visible: fenster.ansicht === "start"
            du: fenster.du
            kapitel: fenster.daten.kapitel.length
            geschafft: fenster.getan.length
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
        Rollfeld {
            id: rolle
            anchors.fill: parent
            visible: fenster.ansicht === "uebersicht"
            Column {
                width: rolle.width - 12
                spacing: 14
                Satz { width: parent.width; px: 28; font.weight: Font.Bold; text: fenster.alles ? "Geschafft, " + fenster.du + "! Du kennst dich jetzt aus." : fenster.getan.length ? "Schön, dass du weitermachst, " + fenster.du + "!" : "Hallo " + fenster.du + "! Hier lernst du deinen Computer kennen." }
                Satz { width: parent.width; px: 18; color: Thema.neben; text: fenster.alles ? "Du kannst jedes Kapitel wiederholen, so oft du magst." : "Ganz in Ruhe, Schritt für Schritt. Du kannst jederzeit aufhören und später weitermachen. Kaputt machst du dabei nichts." }
                Row {
                    spacing: 12
                    Taster { id: los; betont: true; bild: fenster.alles ? "neustart" : "spiel"; px: 20; text: fenster.alles ? "Von vorn" : fenster.getan.length || Anfang.ortSeite > 0 ? "Weitermachen" : "Anfangen"; onClicked: fenster.weiter() }
                    Taster { visible: Anfang.rundgangOffen && fenster.alles; text: "Weiter zum Einrichten"; betont: fenster.alles; onClicked: Anfang.einrichten() }
                }
                Grid {
                    id: gitter
                    width: parent.width
                    columns: Math.max(1, Math.min(3, Math.floor(width / (Anfang.gross ? 340 : 280))))
                    spacing: 12
                    Repeater {
                        model: fenster.daten.kapitel
                        Wahlfeld {
                            required property var modelData
                            required property int index
                            fertig: fenster.getan.includes(modelData.id) ? "sternvoll" : ""
                            dran: !fenster.alles && index === fenster.offenes
                            width: (gitter.width - (gitter.columns - 1) * 12) / gitter.columns
                            height: Anfang.gross ? 126 : 106
                            bild: modelData.bild
                            name: (index + 1) + ". " + modelData.name
                            text: modelData.kurz
                            Accessible.name: "Kapitel " + (index + 1) + ": " + modelData.name + (fertig ? ", geschafft" : "")
                            onNimm: fenster.oeffne(index, 0)
                        }
                    }
                }
            }
        }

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
                anchors { top: oben.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: rat.visible ? rat.top : unten.top; bottomMargin: 10 }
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
                onGeschafftChanged: if (geschafft) vor.forceActiveFocus()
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
        Column {
            anchors.centerIn: parent
            width: Math.min(parent.width, 620)
            visible: fenster.ansicht === "geschafft"
            spacing: 18
            Row { anchors.horizontalCenter: parent.horizontalCenter; spacing: 6; Repeater { model: fenster.daten.kapitel.length; Bild { required property int index; width: 40; height: 40; readonly property bool da: fenster.getan.includes(fenster.daten.kapitel[index].id); zeichen: da ? "sternvoll" : "stern"; farbe: da ? "#f2b134" : Thema.neben } } }
            Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 28; font.weight: Font.Bold; text: fenster.alles ? "Du hast alles geschafft!" : "Kapitel „" + fenster.kapitel.name + "“ geschafft!" }
            Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 18; color: Thema.neben; text: fenster.alles ? "Du kannst jetzt mit deinem Computer umgehen. Alles Weitere lernst du nebenbei. Nachschlagen kannst du hier jederzeit." : "Mach weiter oder gönn dir eine Pause. Rastona merkt sich, wo du bist." }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 12
                Taster { visible: !fenster.alles; text: "Pause machen"; onClicked: fenster.close() }
                Taster { visible: !fenster.alles; betont: true; bild: "vor"; text: "Weiter: " + fenster.daten.kapitel[fenster.offenes].name; onClicked: fenster.oeffne(fenster.offenes, 0) }
                Taster { visible: fenster.alles; betont: true; text: Anfang.rundgangOffen ? "Weiter zum Einrichten" : "Fertig"; onClicked: Anfang.rundgangOffen ? Anfang.einrichten() : fenster.close() }
            }
        }

        // ---- Wörterbuch
        Loader {
            anchors.fill: parent
            active: fenster.ansicht === "woerter"
            sourceComponent: Woerter { begriffe: fenster.daten.begriffe; gruppen: fenster.daten.gruppen }
        }
    }
}
