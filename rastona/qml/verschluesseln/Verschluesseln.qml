import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import "../dateien"

// Alles rund ums Verschlüsseln. Jede Seite gehört zu einem „stand“ in verschluesseln.py; unten rechts steht immer der nächste Schritt.
Window {
    id: fenster
    readonly property var w: D.w
    readonly property string stand: D.stand
    readonly property bool laeuft: w.laeuft === true
    // Über Text, damit die Listen nur bei echten Änderungen neu entstehen
    readonly property string faecherText: JSON.stringify(w.faecher)
    readonly property string laufwerkeText: JSON.stringify(w.laufwerke)
    readonly property var faecher: JSON.parse(faecherText)
    readonly property var laufwerke: JSON.parse(laufwerkeText)
    readonly property bool platte: w.laufwerk.teil !== undefined && w.fach.ort === undefined
    readonly property string worum: w.fach.name || w.laufwerk.anzeige || w.laufwerk.name || ""
    readonly property bool neuesLaufwerk: w.zweck === "laufwerk"
    property bool gelesen: false        // „ich habe nachgesehen“ vor dem Löschen
    property bool mitZettel: true
    readonly property bool zettelDazu: mitZettel && !(neuesLaufwerk && b.typ === "luks1")
    readonly property bool luks1: platte && w.laufwerk.version === "1"      // merkt sich nicht, welcher Schlüssel zum Zettel gehört
    property bool offenLegen: false     // Einstellungen für Experten aufgeklappt
    property var b: ({})                // deren Werte
    property string packart: "7z"
    property bool merken: false
    title: "Verschlüsseln"
    width: 680
    height: 640
    minimumWidth: 520; minimumHeight: 420
    color: F.rahmen
    visible: true
    onClosing: e => { if (laeuft) { e.accepted = false; D.halteAn(); hinweis.zeige(stand === "arbeit" ? "Einen Moment noch. Rastona bringt das sauber zu Ende." : "Einen Moment noch.", false); } else Qt.quit(); }
    Component.onCompleted: { height = Math.min(D.kurz ? minimumHeight : height, Screen.desktopAvailableHeight - 60); richte(); }
    onStandChanged: richte()
    onLaeuftChanged: if (!laeuft && stand === "oeffnen") Qt.callLater(() => { auf.forceActiveFocus(); auf.selectAll(); });     // gleich noch einmal tippen können
    Connections {
        target: D
        function onMeldung(text, zurueck) { hinweis.zeige(text, zurueck); }
        function onNachVorn() { fenster.show(); fenster.raise(); fenster.requestActivate(); }
    }
    function richte() {
        roll.contentY = 0;
        gelesen = false;
        // Nach einem Fehler führt „arbeit“ zurück auf die alte Seite; Getipptes bleibt dann stehen.
        if (stand === "arbeit" || stand === letzter) return;
        letzter = stand;
        neues.leere(); jetzt.text = ""; auf.text = ""; rettung.text = ""; probe.text = "";
        if (stand === "neu") { name.text = neuesLaufwerk ? "" : w.faecher.length ? "" : "Geheim"; mitZettel = true; offenLegen = false; b = ({}); name.forceActiveFocus(); name.selectAll(); }
        else if (stand === "oeffnen") { merken = false; auf.forceActiveFocus(); }
        else if (stand === "zettel") probe.forceActiveFocus();
        else if (stand === "vergessen") rettung.forceActiveFocus();
        else if (stand === "aendern" || stand === "zettelneu" || stand === "auspacken") jetzt.forceActiveFocus();
        else if (stand === "fertig") weiter.forceActiveFocus();
        else grund.forceActiveFocus();
    }
    property string letzter: ""
    function setzeB(k, v) { const x = Object.assign({}, b); if (v === undefined) delete x[k]; else x[k] = v; b = x; }
    function los() {
        if (laeuft) return;
        if (stand === "loeschen") D.neu(w.laufwerk.geraet);
        else if (stand === "neu") D.weiter(name.text, neues.p, neues.p2, zettelDazu, JSON.stringify(neuesLaufwerk || !w.wo ? b : Object.assign({ wo: w.wo }, b)));
        else if (stand === "zettel") D.fuehreAus(probe.text);
        else if (stand === "oeffnen") D.oeffne(auf.text, merken);
        else if (stand === "vergessen") D.rette(rettung.text, neues.p, neues.p2);
        else if (stand === "aendern") D.aendere(jetzt.text, neues.p, neues.p2);
        else if (stand === "zettelneu") D.neuerZettel(jetzt.text);
        else if (stand === "verschicken") D.verpacke(neues.p, neues.p2, packart);
        else if (stand === "auspacken") D.packeAus(jetzt.text);
        else if (stand === "fertig") { if (w.ziel) D.zeige(w.ziel); else D.gehe("start"); }
    }
    readonly property var zurueckZu: ({ fertig: "start", vergessen: "oeffnen", neu: w.dateien.length ? "dateien" : "start", verschicken: "dateien", oeffnen: w.dateien.length ? "dateien" : "start" })
    function zurueck() {
        if (laeuft) { D.halteAn(); return; }
        if (stand === "start" || stand === "dateien" || stand === "auspacken") close();
        else { const z = zurueckZu[stand] || "start"; letzter = ""; D.gehe(z); }
    }
    Shortcut { sequence: "Esc"; onActivated: fenster.zurueck() }

    component Absatz: T { Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 14; lineHeight: 1.15 }
    component Titel: Absatz { font.pixelSize: 20; font.weight: Font.DemiBold; lineHeight: 1 }
    component Zwischen: Absatz { Layout.topMargin: 6; font.pixelSize: 16; font.weight: Font.DemiBold; lineHeight: 1 }
    component Karte: Rectangle {
        default property alias kinder: innen.data
        Layout.fillWidth: true
        implicitHeight: innen.implicitHeight + 28
        radius: F.ecke; color: F.karte; border.color: F.linie
        ColumnLayout { id: innen; x: 16; y: 14; width: parent.width - 32; spacing: 10 }
    }
    component Wahl: RowLayout {
        id: wahl
        property alias an: schalter.an
        property string text
        property string hilfe
        signal geklickt()
        spacing: 12
        Schalter { id: schalter; Accessible.name: wahl.text; activeFocusOnTab: true; Keys.onSpacePressed: wahl.geklickt(); onGeklickt: wahl.geklickt(); border { width: activeFocus ? 2 : 0; color: F.text } }
        ColumnLayout {
            spacing: 1
            Absatz { text: wahl.text }
            Absatz { visible: text !== ""; text: wahl.hilfe; color: F.neben; font.pixelSize: 13 }
        }
    }
    component Auswahl: ColumnLayout {       // eine Frage mit wenigen Antworten
        id: aw
        property string text
        property string hilfe
        property var werte: []
        property var wert
        signal gewaehlt(var v)
        spacing: 6
        Absatz { text: aw.text }
        Absatz { visible: text !== ""; text: aw.hilfe; color: F.neben; font.pixelSize: 13 }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater { model: aw.werte; Knopf { required property var modelData; text: modelData[1]; betont: aw.wert === modelData[0]; onClicked: aw.gewaehlt(modelData[0]) } }
        }
    }
    component Sache: RowLayout {        // Zeichen, Name, Erklärung; rechts Knöpfe
        id: sa
        property string zeichen
        property color ton: F.akzent
        property string text
        property string hilfe
        default property alias knoepfe: rechts.data
        Layout.fillWidth: true
        spacing: 12
        Rectangle { implicitWidth: 40; implicitHeight: 40; radius: F.klein + 2; color: Qt.alpha(sa.ton, .17); Z { anchors.centerIn: parent; width: 22; height: 22; zeichen: sa.zeichen; farbe: sa.ton } }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Absatz { text: sa.text; font.weight: Font.DemiBold; wrapMode: Text.Wrap }
            Absatz { visible: text !== ""; text: sa.hilfe; color: F.neben; font.pixelSize: 13 }
        }
        RowLayout { id: rechts; spacing: 8 }
    }
    // Wiederholtes gehört in Column, Row oder Flow, nie unmittelbar in ein Layout: Qt 6.4 stürzt ab, wenn darin ein Eintrag verschwindet, während die Seite verborgen ist.
    // Das model soll erst gefüllt sein, wenn die Seite zu sehen ist; sonst bleibt die Höhe beim ersten Zeigen 0.
    component Liste: Column {
        property alias model: wieder.model
        property alias delegate: wieder.delegate
        Layout.fillWidth: true
        Layout.preferredWidth: 1    // sonst hinge die Breite an den Einträgen und deren Breite an ihr
        visible: wieder.count > 0
        spacing: 10
        Repeater { id: wieder }
    }
    component Punkt: RowLayout {
        property string text
        property string nr
        spacing: 12
        Rectangle { Layout.alignment: Qt.AlignTop; implicitWidth: 24; implicitHeight: 24; radius: 12; color: Qt.alpha(F.akzent, .18); T { anchors.centerIn: parent; text: nr; color: F.akzentwort; font.weight: Font.DemiBold } }
        Absatz { text: parent.text }
    }

    Item { id: grund; focus: true }
    Flickable {
        id: roll
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: fuss.top }
        contentHeight: inhalt.implicitHeight + 44
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        // Mit Tab erreichte Felder kommen ins Bild.
        readonly property Item aktiv: fenster.activeFocusItem
        onAktivChanged: {
            let i = aktiv;
            while (i && i !== inhalt) i = i.parent;
            if (!i || !aktiv) return;
            const y = aktiv.mapToItem(inhalt, 0, 0).y;
            if (y < contentY) contentY = Math.max(0, y - 20);
            else if (y + aktiv.height + 30 > contentY + height) contentY = Math.min(contentHeight - height, y + aktiv.height + 50 - height);
        }
        ColumnLayout {
            id: inhalt
            x: 24; y: 22
            width: parent.width - 48
            spacing: 12

            Rectangle {     // was schiefging
                visible: fenster.w.zeile !== ""
                Layout.fillWidth: true
                implicitHeight: fehlerzeile.implicitHeight + 22
                radius: F.klein; color: Qt.alpha("#e5484d", .15); border.color: Qt.alpha("#e5484d", .5)
                ColumnLayout {
                    id: fehlerzeile
                    x: 13; y: 11; width: parent.width - 26
                    spacing: 8
                    Absatz { text: fenster.w.zeile; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
                    Knopf { visible: fenster.stand === "start" && !!fenster.w.belegt; text: "Trotzdem schließen"; onClicked: D.schliesse(fenster.w.belegt, true) }
                }
            }

            // ================================================================ Überblick
            Titel { visible: fenster.stand === "start"; text: "Was soll niemand sonst lesen können?" }
            Absatz { visible: fenster.stand === "start"; color: F.neben; text: "Verschlüsselt heißt: Ohne dein Passwort sieht jeder nur Buchstabensalat. Auch wenn der Laptop oder der Stick gestohlen wird." }

            Karte {
                visible: fenster.stand === "start"
                Sache {
                    zeichen: "schloss"; ton: F.akzentwort
                    text: "Geheimfach"
                    hilfe: "Ein Ordner mit Passwort, für Tagebuch, Ausweise oder Verträge."
                    Knopf { text: "Neues Fach"; betont: fenster.faecher.length === 0; enabled: !fenster.w.fehlt.includes("fach"); onClicked: D.neu("") }
                }
                Liste {
                    model: fenster.stand === "start" ? fenster.faecher : []
                    delegate: ColumnLayout {
                        id: fz
                        width: parent.width
                        required property var modelData
                        spacing: 10
                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: F.linie }
                        Sache {
                            zeichen: fz.modelData.offen ? "ordner" : "schloss"; ton: fz.modelData.offen ? "#2f9e62" : "#7b8794"
                            text: fz.modelData.name
                            hilfe: !fz.modelData.da ? "Gerade nicht da. Ist das Laufwerk angesteckt?" : (fz.modelData.offen ? "Offen" : "Geschlossen") + (fz.modelData.zettel ? "" : ", ohne Rettungszettel")
                            Taster { zeichen: "regler"; hilfe: "Passwort, Zettel und mehr"; onClicked: D.verwalte(fz.modelData.ort) }
                            Knopf { visible: !!fz.modelData.offen; text: "Zeigen"; onClicked: D.zeige(fz.modelData.offen) }
                            Knopf { visible: fz.modelData.da; enabled: !fenster.laeuft; text: fz.modelData.offen ? "Schließen" : "Öffnen"; onClicked: fz.modelData.offen ? D.schliesse(fz.modelData.ort, false) : D.willOeffnen(fz.modelData.ort) }
                        }
                    }
                }
                Knopf { visible: !fenster.w.fehlt.includes("fach"); text: "Vorhandenes Fach öffnen …"; implicitHeight: 28; onClicked: D.waehleOrdner("vorhanden") }
            }

            Karte {
                visible: fenster.stand === "start"
                Sache { zeichen: "stick"; ton: "#f0872c"; text: "USB-Stick oder externe Platte"; hilfe: fenster.laufwerke.length ? "Beim Verschlüsseln wird das Laufwerk geleert." : "Stecke das Laufwerk an, dann erscheint es hier." }
                Liste {
                    model: fenster.stand === "start" ? fenster.laufwerke : []
                    delegate: ColumnLayout {
                        id: lz
                        width: parent.width
                        required property var modelData
                        readonly property var schloss: modelData.schloesser[0]
                        spacing: 10
                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: F.linie }
                        Sache {
                            zeichen: lz.schloss ? "schloss" : "stick"; ton: lz.schloss ? (lz.schloss.offen ? "#2f9e62" : "#7b8794") : "#f0872c"
                            text: (lz.schloss && lz.schloss.name ? lz.schloss.name + " · " : "") + lz.modelData.name
                            hilfe: lz.modelData.umfang + (lz.schloss ? ", verschlüsselt" + (lz.schloss.art === "BitLocker" ? " mit BitLocker (Windows)" : "") + (lz.schloss.offen ? ", offen" : "")
                                : lz.modelData.nurlesen ? ", schreibgeschützt" : lz.modelData.verbund ? ", gehört zu einem Verbund" : ", nicht verschlüsselt") + (lz.modelData.wechsel ? "" : ", fest eingebaut")
                            Taster { visible: !!lz.schloss; zeichen: "regler"; hilfe: "Passwort, Zettel und mehr"; onClicked: D.verwalte(lz.schloss.teil) }
                            Knopf { visible: !!lz.schloss && lz.schloss.ort !== ""; text: "Zeigen"; onClicked: D.zeige(lz.schloss.ort) }
                            Knopf { visible: !!lz.schloss; enabled: !fenster.laeuft; text: lz.schloss && lz.schloss.offen ? "Schließen" : "Öffnen"; onClicked: lz.schloss.offen ? D.schliesse(lz.schloss.teil, false) : D.willOeffnen(lz.schloss.teil) }
                            Knopf { visible: !lz.schloss && lz.modelData.waehlbar; enabled: !fenster.w.fehlt.includes("laufwerk"); text: "Verschlüsseln …"; onClicked: D.frageLaufwerk(lz.modelData.geraet) }
                        }
                    }
                }
            }

            Karte {
                visible: fenster.stand === "start"
                Sache {
                    readonly property string st: fenster.w.rechner.stand
                    zeichen: "laptop"; ton: st === "ja" ? "#2f9e62" : "#8a5cf0"
                    text: "Dieser Rechner"
                    hilfe: ({ ja: "Die Festplatte ist verschlüsselt. Sehr gut!", nein: "Die Festplatte ist nicht verschlüsselt.", teils: "Nur ein Teil der Festplatte ist verschlüsselt.", unklar: "Ob die Festplatte verschlüsselt ist, kann Rastona hier nicht erkennen.", "": "Rastona sieht nach …" })[st]
                    Knopf { text: fenster.w.rechner.stand === "ja" ? "Mehr" : "Was heißt das?"; onClicked: D.gehe("rechner") }
                }
            }
            Karte {
                visible: fenster.stand === "start"
                Sache { zeichen: "brief"; ton: "#e0559a"; text: "Datei zum Verschicken"; hilfe: "In „Dateien“ mit rechts anklicken und „Verschlüsseln …“ wählen." }
            }
            Karte {
                visible: fenster.stand === "start" && fenster.w.fehlt.length > 0
                border { color: F.akzent; width: 2 }
                Absatz { font.weight: Font.DemiBold; text: "Es fehlen noch Bausteine" }
                Absatz { text: "Dieser Befehl holt sie. Öffne das Terminal mit Win + T, füge ihn mit Strg + Umschalt + V ein und drücke Eingabe. Danach dieses Fenster neu öffnen." }
                Absatz { visible: text !== ""; text: fenster.w.holen; font.family: "monospace"; font.pixelSize: 13; wrapMode: Text.WrapAnywhere }
                Knopf { visible: fenster.w.holen !== ""; text: "Befehl kopieren"; onClicked: D.kopiere(fenster.w.holen) }
            }
            Knopf { visible: fenster.stand === "start"; text: "Wie funktioniert das, und was ist, wenn ich mein Passwort vergesse?"; onClicked: D.gehe("erklaerung") }

            // ================================================================ Laufwerk: was gelöscht wird
            Titel { visible: fenster.stand === "loeschen"; text: "Dabei wird das Laufwerk geleert" }
            Karte {
                visible: fenster.stand === "loeschen"
                border { color: "#e5484d"; width: 2 }
                Sache {
                    zeichen: "stick"; ton: "#e5484d"
                    text: (fenster.w.laufwerk.name || "") + ", " + (fenster.w.laufwerk.umfang || "")
                    hilfe: (fenster.w.laufwerk.inhaltstext ? "Darauf liegt jetzt: " + fenster.w.laufwerk.inhaltstext : fenster.w.laufwerk.schloesser && fenster.w.laufwerk.schloesser.length ? "Es ist schon verschlüsselt." : "Rastona hat nichts darauf erkannt.") + (D.bastler ? "  (" + fenster.w.laufwerk.geraet + ")" : "")
                    Row {
                        spacing: 8
                        Repeater {
                            model: (fenster.w.laufwerk.inhalt || []).filter(i => i.ort)
                            Knopf { required property var modelData; text: "Nachsehen"; onClicked: D.zeige(modelData.ort) }
                        }
                    }
                }
                Absatz { text: "Alles auf diesem Laufwerk geht verloren. Brauchst du davon noch etwas, kopiere es zuerst auf den Rechner und danach zurück." }
                Absatz { visible: fenster.w.laufwerk.wechsel === false; font.weight: Font.DemiBold; text: "Achtung: Dieses Laufwerk ist fest eingebaut. Liegt darauf vielleicht Windows?" }
                Knopf { visible: fenster.w.backup; text: "Erst ein Backup machen"; onClicked: D.backup() }
                Wahl { text: "Ich habe nachgesehen. Von diesem Laufwerk brauche ich nichts mehr."; an: fenster.gelesen; onGeklickt: fenster.gelesen = !fenster.gelesen }
            }
            Absatz { visible: fenster.stand === "loeschen"; color: F.neben; text: "Gut zu wissen: Das Laufwerk geht danach an jedem Linux-Rechner auf, aber nicht an Windows, am Mac oder am Fernseher. Für andere nimm lieber „Datei zum Verschicken“." }

            // ================================================================ Name und Passwort
            Titel { visible: fenster.stand === "neu"; text: fenster.neuesLaufwerk ? "Name und Passwort für das Laufwerk" : "Dein neues Geheimfach" }
            Karte {
                visible: fenster.stand === "neu"
                T { text: "Name"; color: F.neben }
                Feld { id: name; Layout.fillWidth: true; implicitHeight: 40; font.pixelSize: 16; maximumLength: 60; placeholderText: fenster.neuesLaufwerk ? "Zum Beispiel: Fotos" : "Zum Beispiel: Tagebuch"; Accessible.name: "Name"; onAccepted: neues.erstes.forceActiveFocus() }
                Absatz { color: F.neben; font.pixelSize: 13; text: "Den Namen kann jeder sehen. Schreib nichts Geheimes hinein." }
            }
            Titel { visible: fenster.stand === "vergessen"; text: "Neues Passwort mit dem Rettungszettel" }
            Absatz { visible: fenster.stand === "vergessen"; text: "Hol den Zettel für „" + fenster.worum + "“ und tippe den Schlüssel ab. Striche und große Buchstaben macht Rastona von selbst richtig." }
            Titel { visible: fenster.stand === "aendern"; text: "Passwort ändern" }
            Titel { visible: fenster.stand === "verschicken"; text: "Passwort für die verschlüsselte Datei" }
            Absatz { visible: fenster.stand === "verschicken"; text: "Nimm ein anderes Passwort als sonst, denn du sagst es ja weiter. Einen Rettungszettel gibt es hier nicht: Das Original bleibt bei dir liegen." }
            Titel { visible: fenster.stand === "fach" || fenster.stand === "laufwerk"; text: fenster.worum }
            Karte {
                visible: ["neu", "vergessen", "aendern", "verschicken"].includes(fenster.stand) || fenster.stand === "laufwerk" && fenster.offenLegen
                T { visible: rettung.visible; text: "Schlüssel vom Rettungszettel"; color: F.neben }
                Feld {
                    id: rettung
                    visible: fenster.stand === "vergessen"
                    Layout.fillWidth: true
                    implicitHeight: 42
                    font { pixelSize: 16; family: "monospace"; capitalization: Font.AllUppercase }
                    placeholderText: "ABCD-EFGH-…"
                    Accessible.name: "Schlüssel vom Rettungszettel"
                    onAccepted: neues.erstes.forceActiveFocus()
                }
                Absatz { visible: rettung.visible && rettung.text !== ""; readonly property string mangel: D.pruefeSchluessel(rettung.text); color: mangel ? F.neben : (F.dunkel ? "#6fd39a" : "#1f7a48"); font.pixelSize: 13; text: mangel || "Stimmt, richtig abgetippt." }
                T { visible: altes.visible; text: "Jetziges Passwort"; color: F.neben }
                Geheimfeld { id: altes; visible: fenster.stand === "aendern" || fenster.stand === "laufwerk"; Layout.fillWidth: true; Accessible.name: "Jetziges Passwort"; text: jetzt.text; onTextEdited: jetzt.text = text; onAccepted: neues.erstes.forceActiveFocus() }
                Neues { id: neues; Layout.fillWidth: true; titel: fenster.stand === "neu" || fenster.stand === "verschicken" ? "Passwort" : "Neues Passwort"; onFertig: fenster.los() }
                Absatz { visible: fenster.stand === "neu"; color: F.neben; font.pixelSize: 13; text: "Fünf Wörter sind leicht zu merken und schwer zu erraten. Denk dir dazu eine kleine Geschichte aus." }
                Knopf { visible: fenster.stand === "laufwerk"; text: "Weiteres Passwort eintragen"; onClicked: D.schluesselDazu(jetzt.text, neues.p, neues.p2) }
            }
            Karte {
                visible: fenster.stand === "neu" && D.bastler
                Wahl { text: "Für Experten"; hilfe: "Verfahren, Speicherort und mehr. Die Vorgaben sind gut."; an: fenster.offenLegen; onGeklickt: fenster.offenLegen = !fenster.offenLegen }
                Wahl { visible: fenster.offenLegen && !(fenster.neuesLaufwerk && fenster.b.typ === "luks1"); text: "Mit Rettungszettel"; hilfe: "Ohne ihn ist bei vergessenem Passwort alles verloren."; an: fenster.mitZettel; onGeklickt: fenster.mitZettel = !fenster.mitZettel }

                // Geheimfach
                RowLayout {
                    visible: fenster.offenLegen && !fenster.neuesLaufwerk
                    ColumnLayout {
                        spacing: 1
                        Absatz { text: "Speicherort" }
                        Absatz { color: F.neben; font.pixelSize: 13; wrapMode: Text.WrapAnywhere; text: fenster.w.wo ? fenster.w.wo : "~/Geheimfächer. In einem Cloud-Ordner sieht der Anbieter nur Verschlüsseltes; öffne das Fach dann immer nur an einem Rechner zugleich." }
                    }
                    Knopf { text: "Anderer Ordner …"; onClicked: D.waehleOrdner("wo") }
                }
                Auswahl { visible: fenster.offenLegen && !fenster.neuesLaufwerk; text: "Verfahren"; hilfe: "AES ist auf den meisten Prozessoren am schnellsten, XChaCha20 auf solchen ohne AES-Einheit. AES-SIV übersteht eine doppelte Zufallszahl."
                    werte: [["", "AES-256-GCM"], ["xchacha", "XChaCha20-Poly1305"], ["aessiv", "AES-SIV-512"]]; wert: fenster.b.xchacha ? "xchacha" : fenster.b.aessiv ? "aessiv" : ""
                    onGewaehlt: v => { fenster.setzeB("xchacha", v === "xchacha" ? true : undefined); fenster.setzeB("aessiv", v === "aessiv" ? true : undefined); } }
                Auswahl { visible: fenster.offenLegen && !fenster.neuesLaufwerk; text: "Aufwand beim Raten (scrypt)"; hilfe: "Mehr bremst Angreifer, aber auch dich beim Öffnen. Jede Stufe verdoppelt Zeit und Arbeitsspeicher."
                    werte: [[16, "2¹⁶ (64 MB)"], [18, "2¹⁸ (256 MB)"], [20, "2²⁰ (1 GB)"]]; wert: fenster.b.scryptn || 16; onGewaehlt: v => fenster.setzeB("scryptn", v) }
                Wahl { visible: fenster.offenLegen && !fenster.neuesLaufwerk; text: "Dateinamen lesbar lassen"; hilfe: "Hilft beim Abgleich mit einer Cloud, verrät aber die Namen."; an: !!fenster.b.klarnamen; onGeklickt: fenster.setzeB("klarnamen", an ? undefined : true) }

                // Laufwerk
                Wahl { visible: fenster.offenLegen && fenster.neuesLaufwerk; text: "Alte Daten überschreiben"; hilfe: "Sonst können Fachleute noch finden, was vorher unverschlüsselt darauf lag. Dauert bei großen Laufwerken Stunden. Bei Sticks und SSDs bleiben trotzdem manchmal Reste."; an: !!fenster.b.ueberschreiben; onGeklickt: fenster.setzeB("ueberschreiben", an ? undefined : true) }
                Auswahl { visible: fenster.offenLegen && fenster.neuesLaufwerk; text: "Dateisystem"; hilfe: "exFAT kennt keine Besitzer; praktisch, wenn mehrere Linux-Rechner das Laufwerk benutzen."
                    werte: [["ext4", "ext4"], ["btrfs", "Btrfs"], ["xfs", "XFS"], ["exfat", "exFAT"]]; wert: fenster.b.dateisystem || "ext4"; onGewaehlt: v => fenster.setzeB("dateisystem", v) }
                Auswahl { visible: fenster.offenLegen && fenster.neuesLaufwerk; text: "Verfahren"; hilfe: "Adiantum ist auf Prozessoren ohne AES-Einheit deutlich schneller."
                    werte: [["aes", "AES-XTS, 256 Bit"], ["aes128", "AES-XTS, 128 Bit"], ["adiantum", "Adiantum"], ["serpent", "Serpent-XTS"], ["twofish", "Twofish-XTS"]]; wert: fenster.b.chiffre || "aes"; onGewaehlt: v => fenster.setzeB("chiffre", v) }
                Auswahl { visible: fenster.offenLegen && fenster.neuesLaufwerk; text: "Format"; hilfe: "LUKS1 nur für sehr alte Systeme. Damit gibt es keinen Rettungszettel; trage später einen weiteren Schlüssel ein."; werte: [["luks2", "LUKS2"], ["luks1", "LUKS1"]]; wert: fenster.b.typ || "luks2"; onGewaehlt: v => fenster.setzeB("typ", v) }
                Auswahl { visible: fenster.offenLegen && fenster.neuesLaufwerk && fenster.b.typ !== "luks1"; text: "Aufwand beim Raten (Argon2id)"; hilfe: "So viel Arbeitsspeicher braucht jeder Versuch. Ein Rechner mit weniger kann das Laufwerk nicht öffnen."
                    werte: [[128, "128 MB"], [512, "512 MB"], [1024, "1 GB"], [2048, "2 GB"]]; wert: fenster.b.speicher || 512; onGewaehlt: v => fenster.setzeB("speicher", v) }
                Auswahl { visible: fenster.offenLegen && fenster.neuesLaufwerk && fenster.b.typ !== "luks1"; text: "Sektorgröße"; werte: [[0, "Automatisch"], [512, "512"], [4096, "4096"]]; wert: fenster.b.sektor || 0; onGewaehlt: v => fenster.setzeB("sektor", v || undefined) }
            }

            // ================================================================ Der Zettel
            Titel { visible: fenster.stand === "zettel"; text: "Dein Rettungszettel" }
            Absatz { visible: fenster.stand === "zettel"; text: "Vergisst du das Passwort, ist dieser Schlüssel der einzige Weg zurück. Schreib ihn ab oder drucke ihn, und lege ihn zu wichtigen Papieren. Nicht neben den Rechner!" }
            Karte {
                visible: fenster.stand === "zettel"
                Grid {
                    id: gitter
                    Layout.fillWidth: true
                    columns: 4; spacing: 8
                    Accessible.role: Accessible.StaticText
                    Accessible.name: fenster.w.schluessel.join("-")
                    Repeater {
                        model: fenster.w.schluessel
                        Rectangle {
                            required property string modelData
                            required property int index
                            width: (gitter.width - 24) / 4
                            height: 66; radius: F.klein; color: Qt.alpha(F.text, .055)
                            T { x: 9; y: 5; text: index + 1; color: F.neben; font.pixelSize: 12 }
                            T { anchors.centerIn: parent; anchors.verticalCenterOffset: 5; text: modelData; font { family: "DejaVu Sans Mono"; pixelSize: 24; weight: Font.Bold; letterSpacing: 1 } }
                        }
                    }
                }
                Absatz { color: F.neben; font.pixelSize: 13; text: "Die Ziffern 0 und 1 und die Buchstaben I, O, Y und Z kommen nie vor." }
                RowLayout {
                    spacing: 8
                    Knopf { text: "Drucken"; onClicked: D.drucke() }
                    Knopf { text: "Als PDF speichern …"; onClicked: D.speichereZettel() }
                }
            }
            Karte {
                visible: fenster.stand === "zettel"
                border { color: F.akzent; width: 2 }
                Absatz { font.weight: Font.DemiBold; text: "Kurze Probe: Was steht auf deinem Zettel in Gruppe " + fenster.w.frage + "?" }
                Feld { id: probe; Layout.preferredWidth: 150; implicitHeight: 42; maximumLength: 6; horizontalAlignment: TextInput.AlignHCenter; font { pixelSize: 20; family: "monospace"; capitalization: Font.AllUppercase } Accessible.name: "Gruppe " + fenster.w.frage; onAccepted: fenster.los() }
                Absatz { visible: fenster.neuesLaufwerk; color: F.dunkel ? "#ff8a8a" : "#c42b1c"; text: "Nach dem Klick auf „Leeren und verschlüsseln“ fragt der Rechner nach dem Passwort, mit dem du dich an ihm anmeldest. Danach ist der alte Inhalt weg." }
            }

            // ================================================================ Öffnen
            Titel { visible: fenster.stand === "oeffnen"; text: "„" + fenster.worum + "“ öffnen" }
            Karte {
                visible: fenster.stand === "oeffnen"
                T { text: fenster.w.laufwerk.schlossart === "BitLocker" ? "Passwort oder Wiederherstellungsschlüssel" : "Passwort"; color: F.neben }
                Geheimfeld { id: auf; Layout.fillWidth: true; enabled: !fenster.laeuft; Accessible.name: "Passwort"; onAccepted: fenster.los() }
                Wahl { visible: D.bastler && !fenster.platte; text: "Im Schlüsselbund merken"; hilfe: "Dann öffnet sich das Fach ohne Frage, solange du angemeldet bist. Bequem, aber wer an deinen offenen Rechner kommt, kommt auch ins Fach."; an: fenster.merken; onGeklickt: fenster.merken = !fenster.merken }
                Knopf { visible: fenster.platte ? fenster.w.laufwerk.schlossart === "LUKS" && !fenster.luks1 : !!fenster.w.fach.zettel; text: "Passwort vergessen?"; onClicked: { fenster.letzter = ""; D.gehe("vergessen"); } }
            }

            // ================================================================ Vergessen, ändern, neuer Zettel
            Titel { visible: fenster.stand === "zettelneu"; text: "Neuer Rettungszettel" }
            Absatz { visible: fenster.stand === "zettelneu"; text: "Den alten Zettel verloren, oder es gab nie einen? Rastona macht einen neuen. Ein alter von Rastona gilt danach nicht mehr." }
            Absatz { visible: fenster.stand === "zettelneu" && fenster.w.laufwerk.zettelart === "rechner"; color: F.neben; text: "Gemeint ist das Passwort, das der Rechner gleich nach dem Einschalten verlangt." }

            // ================================================================ Dateien
            Titel { visible: fenster.stand === "dateien"; text: fenster.w.dateien.length === 1 ? "„" + fenster.w.dateien[0] + "“ verschlüsseln" : fenster.w.dateien.length + " Dinge verschlüsseln" }
            Karte {
                visible: fenster.stand === "dateien"
                Sache { zeichen: "schloss"; ton: F.akzentwort; text: "Für mich: ins Geheimfach legen"; hilfe: fenster.faecher.length ? "Rastona kopiert es hinein und prüft jede Datei." : "Du hast noch keins. Rastona legt mit dir eins an." }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater { model: fenster.faecher.filter(f => f.da && !f.nurlesen); Knopf { required property var modelData; text: modelData.name; betont: true; onClicked: D.insFach(modelData.ort) } }
                    Knopf { text: "Neues Fach …"; betont: fenster.faecher.length === 0; enabled: !fenster.w.fehlt.includes("fach"); onClicked: D.neu("") }
                }
            }
            Karte {
                visible: fenster.stand === "dateien"
                Sache { zeichen: "brief"; ton: "#e0559a"; text: "Für andere: zum Verschicken"; hilfe: "Eine Datei mit Passwort, die auch an Windows und Mac aufgeht."; Knopf { text: "Weiter"; enabled: !fenster.w.fehlt.includes("senden"); onClicked: D.gehe("verschicken") } }
            }
            Karte {
                visible: fenster.stand === "verschicken" && D.bastler
                Auswahl { text: "Format"; hilfe: "7z versteckt auch die Dateinamen. ZIP mit AES-256 zeigt sie, und der Explorer von Windows kann es nicht öffnen, 7-Zip schon."; werte: [["7z", "7z (AES-256)"], ["zip", "ZIP (AES-256)"]]; wert: fenster.packart; onGewaehlt: v => fenster.packart = v }
            }
            Titel { visible: fenster.stand === "auspacken"; text: "„" + (fenster.w.dateien[0] || "") + "“ auspacken" }
            Karte {
                visible: fenster.stand === "auspacken" || fenster.stand === "zettelneu"
                T { text: fenster.stand === "auspacken" ? "Passwort der Datei" : "Jetziges Passwort"; color: F.neben }
                Geheimfeld { id: jetzt; Layout.fillWidth: true; Accessible.name: "Passwort"; onAccepted: fenster.los() }
            }

            // ================================================================ Es läuft
            Titel { visible: fenster.stand === "arbeit"; text: fenster.w.titel }
            Rectangle {
                visible: fenster.laeuft
                Layout.fillWidth: true
                implicitHeight: 8; radius: 4; color: Qt.alpha(F.text, .12); clip: true
                Rectangle {
                    id: balken
                    readonly property bool weiss: fenster.w.anteil >= 0
                    property real lauf: 0
                    height: 8; radius: 4; color: F.akzent
                    x: weiss ? 0 : lauf * (parent.width - width)
                    width: weiss ? Math.max(8, parent.width * Math.min(1, fenster.w.anteil)) : parent.width * .25
                    SequentialAnimation on lauf {
                        running: fenster.laeuft && !balken.weiss; loops: Animation.Infinite
                        NumberAnimation { from: 0; to: 1; duration: 900; easing.type: Easing.InOutQuad }
                        NumberAnimation { from: 1; to: 0; duration: 900; easing.type: Easing.InOutQuad }
                    }
                }
            }
            Absatz { visible: fenster.stand === "arbeit"; text: fenster.w.text; color: F.neben }

            // ================================================================ Fertig
            Sache { visible: fenster.stand === "fertig"; zeichen: "haken"; ton: "#2f9e62"; text: fenster.w.titel }
            Absatz { visible: fenster.stand === "fertig" && text !== ""; text: fenster.w.text }
            Karte {
                visible: fenster.stand === "fertig" && fenster.w.originale
                Absatz { text: "Sieh im Fach nach, ob alles da ist. Dann kann das unverschlüsselte Original weg." }
                RowLayout {
                    spacing: 8
                    Knopf { text: "Im Fach nachsehen"; onClicked: D.zeige(fenster.w.ziel) }
                    Knopf { text: "Original in den Papierkorb"; onClicked: D.originaleWeg() }
                }
            }

            // ================================================================ Ein Fach verwalten
            Karte {
                visible: fenster.stand === "fach" || fenster.stand === "laufwerk" && fenster.w.laufwerk.schlossart === "LUKS"
                RowLayout {
                    spacing: 8
                    Knopf { text: "Passwort ändern"; onClicked: { fenster.letzter = ""; D.gehe("aendern"); } }
                    Knopf { visible: !fenster.luks1; text: fenster.w.fach.ort && !fenster.w.fach.zettel ? "Rettungszettel anlegen" : "Neuer Rettungszettel"; onClicked: D.gehe("zettelneu") }
                    Knopf { visible: !fenster.luks1 && !fenster.w.fach.ort || !!fenster.w.fach.zettel; text: "Passwort vergessen"; onClicked: { fenster.letzter = ""; D.gehe("vergessen"); } }
                }
            }
            Absatz { visible: fenster.stand === "laufwerk" && fenster.w.laufwerk.schlossart === "BitLocker"; text: "Dieses Laufwerk stammt von Windows. Öffnen geht hier, das Passwort änderst du an einem Windows-Rechner." }
            Karte {
                visible: fenster.stand === "fach"
                Auswahl { text: "Von selbst schließen, wenn niemand es benutzt"; werte: [[10, "nach 10 Minuten"], [30, "nach 30 Minuten"], [60, "nach 1 Stunde"], [240, "nach 4 Stunden"], [0, "nie"]]; wert: fenster.w.fach.zu_nach; onGewaehlt: v => D.setzeFach("zu_nach", v) }
                Wahl { text: "Beim Sperren des Bildschirms schließen"; hilfe: "Geht nur, wenn darin keine Datei mehr offen ist. Beim Abmelden schließt Rastona immer."; an: !!fenster.w.fach.beim_sperren; onGeklickt: D.setzeFach("beim_sperren", !an) }
                Wahl { visible: D.bastler; text: "Nur zum Lesen öffnen"; an: !!fenster.w.fach.nurlesen; onGeklickt: D.setzeFach("nurlesen", !an) }
                Wahl { visible: D.bastler && !!fenster.w.fach.merken; text: "Passwort im Schlüsselbund"; an: !!fenster.w.fach.merken; onGeklickt: D.setzeFach("merken", false) }
                Absatz { visible: !!fenster.w.fach.offen; color: F.neben; font.pixelSize: 13; text: "Gilt ab dem nächsten Öffnen." }
            }
            Karte {
                visible: fenster.stand === "fach"
                Absatz { text: "Sichern und umziehen" ; font.weight: Font.DemiBold }
                Absatz { text: "Kopiere den verschlüsselten Ordner im Ganzen, am besten bei geschlossenem Fach. Löschst du ihn, ist der Inhalt weg." }
                Absatz { color: F.neben; font.pixelSize: 13; wrapMode: Text.WrapAnywhere; text: fenster.w.fach.ort || "" }
                RowLayout {
                    spacing: 8
                    Knopf { text: "In „Dateien“ zeigen"; onClicked: D.zeige(fenster.w.fach.ort) }
                    Knopf { visible: D.bastler; text: "Aus der Liste nehmen"; onClicked: D.vergissFach() }
                }
            }
            Karte {
                visible: fenster.stand === "laufwerk" && D.bastler && fenster.w.laufwerk.schlossart === "LUKS"
                T { text: "Für Experten"; color: F.neben }
                Absatz { visible: !!d.version; readonly property var d: fenster.w.schluessellager; text: "LUKS" + d.version + ", " + d.chiffre + ", " + d.bits + " Bit" + (d.sektor ? ", Sektoren mit " + d.sektor + " Byte" : "") }
                Liste {
                    model: fenster.stand === "laufwerk" && fenster.w.schluessellager.slots || []
                    delegate: RowLayout {
                        width: parent.width
                        id: sl
                        required property var modelData
                        Absatz { font.pixelSize: 13; text: "Platz " + sl.modelData.nr + ": " + ({ "kniff-passwort": "Passwort", "kniff-rettung": "Rettungszettel", "": "weiterer Schlüssel" }[sl.modelData.rolle] || sl.modelData.rolle) + " (" + sl.modelData.kdf + (sl.modelData.speicher ? ", " + sl.modelData.speicher + " MB" : "") + ")" }
                        Knopf { text: "Entfernen"; implicitHeight: 28; enabled: !fenster.laeuft && fenster.w.schluessellager.slots.length > 1; onClicked: { if (jetzt.text) D.schluesselWeg(sl.modelData.nr, jetzt.text); else { fenster.offenLegen = true; hinweis.zeige("Tippe oben zuerst ein Passwort ein, das danach noch gilt.", false); } } }
                    }
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Knopf { text: "Schlüssel ansehen"; enabled: !fenster.laeuft; onClicked: D.liesSchluessel() }
                    Knopf { text: "Weiterer Schlüssel …"; onClicked: fenster.offenLegen = !fenster.offenLegen }
                    Knopf { text: "Kopf sichern …"; enabled: !fenster.laeuft; onClicked: D.sichereKopf() }
                }
                Absatz { color: F.neben; font.pixelSize: 13; text: "Im Kopf stehen die Schlüssel. Wird er beschädigt, öffnet auch das richtige Passwort nichts mehr." }
            }

            // ================================================================ Der ganze Rechner
            Titel { visible: fenster.stand === "rechner"; text: "Ist dieser Rechner verschlüsselt?" }
            Karte {
                visible: fenster.stand === "rechner"
                Absatz { color: F.neben; font.pixelSize: 13; text: "So sieht es gerade aus" }       // Braucht die Karte auch als festen Inhalt: Mit einer Liste allein bleibt sie beim ersten Zeigen leer.
                Liste {
                    model: fenster.stand === "rechner" ? fenster.w.rechner.teile : []
                    delegate: Sache {
                        width: parent.width
                        required property var modelData
                        zeichen: modelData.an ? "schloss" : modelData.an === false ? "zu" : "info"; ton: modelData.an ? "#2f9e62" : modelData.an === false ? "#e5484d" : "#7b8794"
                        text: modelData.name
                        hilfe: modelData.an ? "Verschlüsselt" : modelData.an === false ? "Nicht verschlüsselt" + (modelData.name === "Auslagerung" ? ". Hierhin legt der Rechner manchmal Teile des Arbeitsspeichers, auch aus offenen Geheimfächern." : "") : "Nicht zu erkennen"
                    }
                }
            }
            Absatz { visible: fenster.stand === "rechner" && fenster.w.rechner.stand === "ja"; text: "Wer den ausgeschalteten Rechner stiehlt, kann nichts lesen. Solange er läuft, schützt ihn nur die Bildschirmsperre (Win + L)." }
            Karte {
                visible: fenster.stand === "rechner" && fenster.w.rechner.geraet !== "" && !fenster.w.fehlt.includes("laufwerk")
                Absatz { font.weight: Font.DemiBold; text: "Hast du dafür einen Rettungszettel?" }
                Absatz { text: "Vergisst du das Passwort, das der Rechner beim Einschalten verlangt, ist sonst alles darauf verloren. Rastona trägt einen zweiten Schlüssel ein. An deinen Dateien ändert sich dabei nichts." }
                RowLayout {
                    spacing: 8
                    Knopf { visible: fenster.w.rechner.version !== "1"; text: "Rettungszettel anlegen"; betont: true; onClicked: D.rechnerZettel("zettelneu") }
                    Knopf { text: "Passwort ändern"; onClicked: { fenster.letzter = ""; D.rechnerZettel("aendern"); } }
                    Knopf { visible: D.bastler; text: "Alle Schlüssel"; onClicked: D.rechnerZettel("laufwerk") }
                }
            }
            Absatz { visible: fenster.stand === "rechner" && ["nein", "teils", "unklar"].includes(fenster.w.rechner.stand); text: "Nicht verschlüsselt heißt: Wer den Rechner stiehlt oder die Festplatte ausbaut, kann deine Dateien lesen. Das Anmelde-Passwort hält ihn nicht auf." }
            Karte {
                visible: fenster.stand === "rechner" && ["nein", "teils", "unklar"].includes(fenster.w.rechner.stand)
                Zwischen { Layout.topMargin: 0; text: "Sofort möglich" }
                Absatz { text: "Lege Wichtiges in ein Geheimfach. Dafür muss nichts neu installiert werden." }
                Knopf { text: "Geheimfach anlegen"; betont: true; enabled: !fenster.w.fehlt.includes("fach"); onClicked: D.neu("") }
                Zwischen { text: "Der ganze Rechner: nur beim Neuinstallieren" }
                Absatz { text: "Eine Festplatte, auf der Linux schon läuft, verschlüsselt Rastona nicht nachträglich. Geht dabei etwas schief, etwa weil der Strom ausfällt, ist alles weg. Sicher geht es so:" }
                Punkt { nr: "1"; text: "Ein Backup auf ein anderes Laufwerk machen und nachsehen, ob es sich öffnen lässt." }
                Punkt { nr: "2"; text: "Linux vom USB-Stick neu installieren. Bei „Installationsart“ auf „Erweiterte Funktionen“ klicken, LVM wählen und das Kästchen zum Verschlüsseln ankreuzen. Die Festplatte wird dabei geleert, auch ein Windows darauf." }
                Punkt { nr: "3"; text: "Das Passwort aufschreiben. Der Rechner fragt danach bei jedem Einschalten." }
                Punkt { nr: "4"; text: "Rastona einrichten, das Backup zurückholen und hier einen Rettungszettel anlegen." }
                Knopf { visible: fenster.w.backup; text: "Backup machen"; onClicked: D.backup() }
            }

            // ================================================================ Erklärung
            Titel { visible: fenster.stand === "erklaerung"; text: "So funktioniert Verschlüsseln" }
            Liste {
                spacing: 12
                model: fenster.stand !== "erklaerung" ? [] : [
                    ["schloss", "Was passiert da?", "Der Rechner verwandelt deine Dateien in Buchstabensalat. Nur mit deinem Passwort wird daraus wieder das Original. Das ist wie ein Tresor, bei dem ohne Schlüssel nicht einmal der Hersteller hineinkommt."],
                    ["info", "Und wenn ich mein Passwort vergesse?", "Dann nimmst du den Rettungszettel. Mit seinem Schlüssel öffnest du alles und wählst ein neues Passwort. Hast du Passwort und Zettel verloren, sind die Daten weg. Für immer. Es gibt keine Hintertür, auch nicht für Rastona."],
                    ["blatt", "Wohin mit dem Zettel?", "Zu Ausweis und Verträgen, oder zu jemandem, dem du vertraust. Nicht neben den Rechner und nicht als Foto auf dem Handy."],
                    ["auge", "Wovor schützt das?", "Vor Dieben, vor neugierigen Findern und davor, dass jemand die Festplatte ausbaut."],
                    ["blitz", "Wovor nicht?", "Solange ein Fach oder Laufwerk offen ist, können alle Programme auf deinem Rechner hineinsehen, auch Schadprogramme. Schließe es, wenn du fertig bist. Listen wie „Zuletzt benutzt“ können Dateinamen verraten."],
                    ["runterladen", "Brauche ich trotzdem ein Backup?", "Ja! Verschlüsseln schützt vor fremden Augen, nicht vor Verlust. Geht der Stick kaputt, hilft nur eine Kopie."],
                    ["stick", "Was lässt sich nachträglich verschlüsseln?", "Dateien und Ordner jederzeit. Sticks und externe Platten auch, sie werden dabei aber geleert. Die Festplatte mit Linux nur, wenn du neu installierst."]]
                delegate: Karte { id: kk; required property var modelData; width: parent.width; Sache { zeichen: kk.modelData[0]; ton: F.akzentwort; text: kk.modelData[1] } Absatz { text: kk.modelData[2] } }
            }
        }
    }
    Rectangle {     // zeigt, wie weit es noch geht
        visible: roll.contentHeight > roll.height
        x: parent.width - 7; width: 4; radius: 2; color: Qt.alpha(F.text, .25)
        height: Math.max(30, roll.height * roll.height / roll.contentHeight)
        y: roll.contentY / Math.max(1, roll.contentHeight - roll.height) * (roll.height - height)
    }

    // Unten rechts immer derselbe Platz für „weiter“
    Rectangle {
        id: fuss
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 62; color: F.karte
        Rectangle { width: parent.width; height: 1; color: F.linie }
        RowLayout {
            anchors { fill: parent; leftMargin: 20; rightMargin: 20 }
            spacing: 10
            Item { Layout.fillWidth: true }
            Knopf {
                visible: fenster.stand !== "arbeit" || fenster.w.anteil >= 0
                text: fenster.stand === "arbeit" ? "Abbrechen" : ["start", "dateien", "auspacken"].includes(fenster.stand) ? "Schließen" : fenster.stand === "fertig" ? "Zum Überblick" : "Zurück"
                enabled: !fenster.laeuft || fenster.stand === "arbeit"
                onClicked: fenster.zurueck()
            }
            Knopf {
                id: weiter
                readonly property var worte: ({ loeschen: "Weiter", neu: fenster.zettelDazu ? "Weiter" : fenster.neuesLaufwerk ? "Leeren und verschlüsseln" : "Anlegen", zettel: fenster.w.zweck === "neuerzettel" ? "Fertig" : fenster.neuesLaufwerk ? "Leeren und verschlüsseln" : "Fach anlegen",
                                                oeffnen: "Öffnen", vergessen: "Passwort eintragen", aendern: "Passwort ändern", zettelneu: "Weiter", verschicken: "Verschlüsseln", auspacken: "Auspacken", fertig: fenster.w.ziel ? "Zeigen" : "Fertig" })
                visible: worte[fenster.stand] !== undefined
                enabled: !fenster.laeuft && (fenster.stand !== "loeschen" || fenster.gelesen) && (fenster.stand !== "zettel" || probe.text.length >= 4)
                betont: true
                rot: fenster.neuesLaufwerk && (fenster.stand === "zettel" || fenster.stand === "neu" && !fenster.zettelDazu)
                text: worte[fenster.stand] || ""
                onClicked: fenster.los()
            }
        }
    }
    Hinweis { id: hinweis; anchors { horizontalCenter: parent.horizontalCenter; bottom: fuss.top; bottomMargin: 12 } }
}
