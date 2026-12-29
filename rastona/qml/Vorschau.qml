import QtQuick
import QtQuick.Window

// Kleine Bilder der offenen Fenster über dem Knopf eines Programms. Ein Klick holt das Fenster, das Kreuz schließt es.
Window {
    id: vorschau
    property var lage: K.lage           // Leiste, aus der der Knopf stammt
    property Item wo: null              // Knopf in der Leiste, unter dem die Maus steht
    property var fenster: []
    property var karten: []
    property bool aufKnopf: false
    readonly property int ueber: wo && wo.ueber || 0       // so weit ragt der Knopf unter der Lupe über die Leiste hinaus
    property point ort                  // Mitte des Knopfs auf dem Bildschirm
    readonly property bool quer: lage.seite === "unten" || lage.seite === "oben"
    readonly property bool gross: karten.length < 5
    readonly property real mal: K.skin.werte.vorschaugroesse / 100
    readonly property int breit: Math.round((gross ? 236 : 170) * mal)
    readonly property int hoch: Math.round((gross ? 150 : 110) * mal)
    flags: Qt.ToolTip | Qt.FramelessWindowHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    title: "Rastona-Vorschau"
    visible: false
    // Selbst gerechnet: Die Reihe kennt ihre Breite erst, wenn das Fenster schon zu sehen ist. Beim ersten Öffnen läge es sonst
    // einen Augenblick lang über dem Knopf und finge Klicks und Mausrad ab.
    width: Math.max(1, karten.length) * (breit + 16) + 12 + 48
    height: hoch + 44 + 12 + 48
    x: quer ? Math.max(lage.schirm.x - 24, Math.min(ort.x - width / 2, lage.schirm.x + lage.schirm.width - width + 24))
            : lage.seite === "links" ? lage.frei.x - 18 + ueber : lage.frei.x + lage.frei.width - width + 18 - ueber
    y: !quer ? Math.max(lage.schirm.y - 24, Math.min(ort.y - height / 2, lage.schirm.y + lage.schirm.height - height + 24))
             : lage.seite === "oben" ? lage.frei.y - 18 + ueber : lage.frei.y + lage.frei.height - height + 18 - ueber

    // Sind schon Bilder zu sehen und die Maus streift einen anderen Knopf, ist sie vielleicht nur schräg zu einem Bild unterwegs.
    // Dann bleiben sie stehen, bis klar ist, wohin sie will.
    function zeige(knopf, nummern) {
        if (visible && wo && wo !== knopf) { weg.stop(); naechster = knopf; folge(); } else wechsle(knopf, nummern);
    }
    function wechsle(knopf, nummern) {
        weg.stop();
        folger.stop();
        naechster = null;
        if (nummern.length === 0) { zu(); return; }
        aufKnopf = true;
        wo = knopf;
        fenster = Array.from(nummern);  // Kopie: Qt 6.8 gibt sonst die lebende Liste des Modells weiter, und erneuere() sähe keinen Unterschied
        if (visible) oeffne(); else bald.restart();
    }
    // Ein Klick will die Bilder gleich sehen; liegen sie schon da, gehen sie wieder zu.
    function sofort(knopf, nummern) {
        if (visible && wo === knopf) { zu(); return; }
        wechsle(knopf, nummern);
        bald.stop();
        oeffne();
    }
    function verlasse(knopf) {
        if (knopf === naechster) naechster = null;
        if (knopf !== wo) return;
        aufKnopf = false;
        bald.stop();
        if (visible) folge();
    }

    // ---- Der direkte Weg vom Knopf zu einem Bild: Solange die Maus auf die Bilder zufährt, bleiben sie da.
    property Item naechster: null       // Knopf, über dem die Maus inzwischen steht
    readonly property bool unterwegs: folger.running
    property var spur: []               // letzte Orte der Maus, älteste zuerst; über rund 0,12 s gemittelt stört kein Zittern
    property int steht: 0               // Millisekunden ohne Bewegung
    property int abseits: 0             // Millisekunden, in denen sie woandershin fuhr
    function folge() {
        if (folger.running) return;
        spur = [K.mausort()];
        steht = abseits = 0;
        folger.start();
    }
    // Trifft der Strahl von a durch b die Bilder? Das gilt für jede Seite, an der die Leiste liegen kann.
    function zielt(a, b) {
        const luft = 12;
        let von = 0, bis = Infinity;
        for (const [o, d, anfang, ende] of [[a.x, b.x - a.x, x + 24 - luft, x + width - 24 + luft], [a.y, b.y - a.y, y + 24 - luft, y + height - 24 + luft]]) {
            if (d === 0) {
                if (o < anfang || o > ende) return false;
            } else {
                von = Math.max(von, Math.min((anfang - o) / d, (ende - o) / d));
                bis = Math.min(bis, Math.max((anfang - o) / d, (ende - o) / d));
            }
        }
        return von <= bis;
    }
    Timer {
        id: folger
        interval: 30
        repeat: true
        onTriggered: {
            const p = K.mausort(), a = vorschau.spur[0], k = vorschau.naechster;
            if (Math.hypot(p.x - a.x, p.y - a.y) < 3) {
                vorschau.steht += interval;
            } else {
                vorschau.steht = 0;
                vorschau.abseits = vorschau.zielt(a, p) ? 0 : vorschau.abseits + interval;
            }
            vorschau.spur = vorschau.spur.concat([p]).slice(-4);
            // Hat der Nachbar selbst Bilder, kommt er bald dran. Sonst gibt es dort nichts zu sehen, und ein langsamer Bogen
            // unter den Bildern entlang darf dauern; erst wer sie seitlich verlässt, will sicher weg.
            const neben = vorschau.quer ? p.x > vorschau.x && p.x < vorschau.x + vorschau.width : p.y > vorschau.y && p.y < vorschau.y + vorschau.height;
            if (vorschau.steht < 300 && vorschau.abseits < (k && k.nummern.length > 0 ? 90 : neben ? 900 : 250)) return;
            if (k) vorschau.wechsle(k, k.nummern); else vorschau.zu();
        }
    }
    // Ein Fenster kam dazu oder ging zu, während die Bilder zu sehen sind
    function erneuere(nummern) {
        const neu = Array.from(nummern), alt = Array.from(fenster);
        if (neu.join() === alt.join()) return;
        fenster = neu;
        if (neu.length === 0) zu(); else if (visible) oeffne();
    }
    function zu() { aufKnopf = false; bald.stop(); weg.stop(); folger.stop(); naechster = null; visible = false; karten = []; wo = null; }
    function oeffne() {
        if (!wo || K.modus !== "") return;
        karten = Ideen.vorschauen(fenster);
        if (karten.length === 0) { zu(); return; }
        ort = wo.mapToGlobal(wo.width / 2, wo.height / 2);
        lage = K.leisteBei(ort.x, ort.y);
        visible = true;
    }
    Timer { id: bald; interval: K.skin.werte.vorschauverzug; onTriggered: vorschau.oeffne() }
    Timer { id: weg; interval: 260; onTriggered: if (!drin.hovered && !vorschau.aufKnopf) vorschau.zu() }
    Connections { target: K; function onOffenGeaendert() { if (K.modus !== "") vorschau.zu(); } }

    Kasten {
        anchors.fill: parent
        anchors.margins: 24
        HoverHandler { id: drin; onHoveredChanged: if (hovered) { weg.stop(); folger.stop(); vorschau.naechster = null; } else weg.restart() }
        Row {
            id: reihe
            x: 6; y: 6
            Repeater {
                model: vorschau.karten
                Item {
                    id: karte
                    required property var modelData
                    readonly property real mass: Math.min(vorschau.breit / modelData.breite, vorschau.hoch / modelData.hoehe)
                    width: vorschau.breit + 16
                    height: vorschau.hoch + 44
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.titel
                    Rectangle { anchors.fill: parent; radius: Thema.ecke; color: Qt.alpha(Thema.text, maus.hovered ? .13 : 0) }
                    Schrift {
                        anchors { left: parent.left; right: kreuz.left; top: parent.top; margins: 8; topMargin: 9 }
                        text: karte.modelData.titel
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        font.pixelSize: 13
                    }
                    Item {
                        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: parent.bottom; margins: 8; topMargin: 36 }
                        Image {
                            visible: karte.modelData.vorschau !== ""
                            anchors.centerIn: parent
                            width: karte.modelData.breite * karte.mass
                            height: karte.modelData.hoehe * karte.mass
                            source: visible ? K.ganz(karte.modelData.vorschau) : ""
                            cache: false
                            smooth: true
                            mipmap: true
                        }
                        Bild { visible: karte.modelData.vorschau === ""; anchors.centerIn: parent; width: 56; height: 56; symbol: karte.modelData.symbol }
                    }
                    HoverHandler { id: maus }
                    MouseArea {
                        anchors.fill: parent
                        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                        onClicked: e => {
                            const nr = karte.modelData.nr;
                            if (e.button === Qt.MiddleButton) K.fensterZu([nr]); else K.fensterVor(nr);
                            vorschau.zu();      // zuletzt: Danach gibt es diese Karte nicht mehr.
                        }
                    }
                    Rectangle {
                        id: kreuz
                        visible: maus.hovered
                        anchors { right: parent.right; top: parent.top; margins: 3 }
                        width: 28; height: 28
                        radius: Thema.ecke
                        color: zumaus.containsMouse ? "#c42b1c" : "transparent"
                        Bild { anchors.centerIn: parent; width: 16; height: 16; zeichen: "zu"; farbe: zumaus.containsMouse ? "#ffffff" : Thema.text }
                        Accessible.role: Accessible.Button
                        Accessible.name: "Schließen"
                        MouseArea {
                            id: zumaus
                            anchors.fill: parent
                            hoverEnabled: true
                            onClicked: {
                                const nr = karte.modelData.nr;
                                K.fensterZu([nr]);
                                vorschau.fenster = vorschau.fenster.filter(n => n !== nr);
                                vorschau.karten = vorschau.karten.filter(k => k.nr !== nr);
                                if (vorschau.karten.length === 0) vorschau.zu();
                            }
                        }
                    }
                }
            }
        }
    }
}
