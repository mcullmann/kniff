import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import "../dateien"

// Das Fenster „Fresser“: oben die drei Füllstände, darunter das Kachelbild und rechts, was zur gewählten Kachel gehört.
Window {
    id: w
    readonly property string seite: D.werte.seite
    readonly property bool platte: seite === "platte"
    readonly property bool bastler: D.werte.bastler
    readonly property var s: D.stand
    readonly property var a: D.angaben
    readonly property var marken: D.vorgemerkt
    title: "Fresser"
    minimumWidth: 640; minimumHeight: 460
    color: F.rahmen
    Component.onCompleted: {    // erst die Größe, dann zeigen: Sonst rückt die Fensterverwaltung ein winziges Fenster in die Mitte
        const f = D.frei, titel = 34;       // die Titelleiste gehört nicht zur Höhe des Fensters
        width = Math.min(D.werte.fenster[0], f.width - 20);
        height = Math.min(D.werte.fenster[1], f.height - titel - 6, Screen.height - 80);
        x = f.x + (f.width - width) / 2;
        y = f.y + titel + Math.max(0, (f.height - titel - height) / 2 - 10);
        show();
    }
    onClosing: { if (visibility === Window.Windowed && height < Screen.desktopAvailableHeight - 90) D.setze("fenster", [width, height]); Qt.quit(); }
    Connections {
        target: D
        function onMeldung(text, zurueck) { hinweis.zeige(text, zurueck); }
        function onNachVorn() { w.show(); w.raise(); w.requestActivate(); bild.forceActiveFocus(); }
    }
    function wirfWeg() {
        if (marken.zahl || platte && a && !a.schutz) D.wirfWeg(D.wahl);
        else if (a && a.schutz) hinweis.zeige(a.schutz, false);
    }
    function schliesse() {      // Esc: erst die Auswahl, dann eine Ebene höher, zuletzt das Fenster
        if (D.wahl !== "") D.waehle("");
        else if (!D.hoch()) close();
    }
    Shortcut { sequence: "Esc"; onActivated: w.schliesse() }
    Shortcut { sequences: ["F5", "Ctrl+R"]; onActivated: D.neuMessen() }
    Shortcut { sequence: "Ctrl+Z"; onActivated: D.nimmZurueck() }
    Shortcut { sequences: ["Alt+1", "Ctrl+1"]; onActivated: D.zeigeSeite("platte") }
    Shortcut { sequences: ["Alt+2", "Ctrl+2"]; onActivated: D.zeigeSeite("ram") }
    Shortcut { sequences: ["Alt+3", "Ctrl+3"]; onActivated: D.zeigeSeite("cpu") }
    Shortcut { sequences: ["Ctrl+W", "Ctrl+Q"]; onActivated: w.close() }

    Rectangle {
        width: parent.width; height: 190
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.alpha(F.akzent, F.dunkel ? .16 : .12) }
            GradientStop { position: 1; color: Qt.alpha(F.akzent, 0) }
        }
    }

    component Zeilentext: T { Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone; lineHeight: 1.12 }

    ColumnLayout {
        anchors { fill: parent; margins: 12 }
        spacing: 12

        // ---- Die drei Füllstände sind zugleich die Reiter
        RowLayout {
            spacing: 12
            Repeater {
                model: [{ id: "platte", name: "Speicherplatz", kurz: "Platz", zeichen: "platte" }, { id: "ram", name: "Arbeitsspeicher", kurz: "RAM", zeichen: "gitter" }, { id: "cpu", name: "Prozessor", kurz: "Prozessor", zeichen: "chip" }]
                Rectangle {
                    id: r
                    required property var modelData
                    required property int index
                    readonly property bool an: w.seite === modelData.id
                    readonly property real voll: w.s[modelData.id].voll
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    implicitHeight: 70
                    radius: F.ecke
                    color: Qt.alpha(F.karte, an ? 1 : 0)
                    border.width: an || activeFocus ? 2 : 1
                    border.color: an ? F.akzent : activeFocus ? F.text : F.linie
                    activeFocusOnTab: true
                    Accessible.role: Accessible.PageTab
                    Accessible.name: modelData.name + ", " + w.s[modelData.id].text
                    Accessible.onPressAction: D.zeigeSeite(modelData.id)
                    Keys.onSpacePressed: D.zeigeSeite(modelData.id)
                    Keys.onReturnPressed: D.zeigeSeite(modelData.id)
                    Behavior on color { ColorAnimation { duration: F.dauer / 2; easing.type: Easing.InOutQuad } }
                    Rectangle { anchors.fill: parent; radius: parent.radius; color: Qt.alpha(F.text, r.an ? 0 : rm.containsMouse ? .09 : .04); Behavior on color { ColorAnimation { duration: F.dauer / 2; easing.type: Easing.InOutQuad } } }
                    Z { id: rz; x: 16; y: 13; width: 24; height: 24; zeichen: r.modelData.zeichen; farbe: r.an ? F.akzentwort : F.neben }
                    T { anchors { left: rz.right; leftMargin: 12; right: rt.left; rightMargin: 8; verticalCenter: rz.verticalCenter } text: w.width < 860 ? r.modelData.kurz : r.modelData.name; font.pixelSize: 16; font.weight: r.an ? Font.DemiBold : Font.Normal }
                    T { id: rt; anchors { right: parent.right; rightMargin: 16; verticalCenter: rz.verticalCenter } text: w.s[r.modelData.id].text; color: F.neben }
                    Rectangle {
                        x: 16; y: 48; width: parent.width - 32; height: 8; radius: 4; color: Qt.alpha(F.text, .12)
                        Rectangle {
                            height: 8; radius: 4; width: Math.max(8, parent.width * Math.min(1, r.voll))
                            color: r.voll > .9 ? "#e5484d" : r.voll > .75 ? "#f0872c" : F.akzent
                            Behavior on width { NumberAnimation { duration: F.dauer * 2; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
                        }
                    }
                    MouseArea { id: rm; anchors.fill: parent; hoverEnabled: true; onClicked: { D.zeigeSeite(r.modelData.id); bild.forceActiveFocus(); } }
                }
            }
        }

        // ---- Wo wird gemessen, und wo stehe ich gerade?
        RowLayout {
            visible: w.platte
            spacing: 6
            Taster { hoehe: 32; zeichen: "aufwaerts"; hilfe: "Eine Ebene höher (Rücktaste)"; enabled: D.weg.length > 1; onClicked: D.hoch() }
            Taster { id: wo; hoehe: 32; zeichen: (D.orte.find(o => o.an) || { zeichen: "ordner" }).zeichen; wort: (D.orte.find(o => o.an) || { name: "" }).name; klappt: true; hilfe: "Etwas anderes messen"
                onClicked: { const p = mapToItem(null, 0, height + 5); menue.zeige(D.orte.map(o => ({ name: o.name, zeichen: o.zeichen, haken: o.an, tu: () => D.miss(o.ort) })), p.x, p.y); } }
            Item {
                Layout.fillWidth: true; implicitHeight: 32; clip: true
                Row {
                    id: krumen
                    x: Math.min(0, parent.width - width)
                    height: parent.height
                    Repeater {
                        model: D.weg.slice(1)
                        Row {
                            required property var modelData
                            height: krumen.height
                            Z { anchors.verticalCenter: parent.verticalCenter; width: 13; height: 13; zeichen: "vor"; farbe: F.neben }
                            Taster { anchors.verticalCenter: parent.verticalCenter; hoehe: 30; wort: modelData.name; onClicked: D.hinein(modelData.id) }
                        }
                    }
                }
            }
            T { visible: !w.s.misst; text: w.s.hier; font.weight: Font.DemiBold }
            Row {
                visible: w.s.misst
                spacing: 8
                Z {
                    anchors.verticalCenter: parent.verticalCenter; width: 17; height: 17; zeichen: "neustart"; farbe: F.akzentwort
                    RotationAnimation on rotation { running: w.s.misst && F.d.tempo > 0; from: 0; to: 360; duration: 1300; loops: Animation.Infinite }
                }
                T { anchors.verticalCenter: parent.verticalCenter; text: "Misst … " + w.s.anzahl + ", " + w.s.summe }
            }
            Taster { visible: w.s.misst; hoehe: 32; zeichen: "zu"; hilfe: "Messen anhalten"; onClicked: D.halteAn() }
            Taster { visible: !w.s.misst; hoehe: 32; zeichen: "neustart"; hilfe: "Neu messen (F5)"; onClicked: D.neuMessen() }
            Taster { id: mehr; visible: w.bastler; hoehe: 32; zeichen: "regler"; hilfe: "Für Experten"
                onClicked: {
                    const p = mapToItem(null, 0, height + 5), v = D.werte, e = (k, x, n) => ({ name: n, haken: v[k] === x, tu: () => D.setze(k, x) });
                    menue.zeige([{ name: "Kacheln so groß wie", aus: true }, e("was", "groesse", "der belegte Platz"), e("was", "laenge", "die Länge der Dateien"), e("was", "anzahl", "die Zahl der Dateien"), { trenner: true },
                                 { name: "Farbe zeigt", aus: true }, e("farbe", "art", "die Art der Dateien"), e("farbe", "alter", "wann zuletzt geändert"), { trenner: true },
                                 { name: "Ebenen", aus: true }, e("tief", 1, "1"), e("tief", 2, "2"), e("tief", 3, "3"), e("tief", 4, "4")], p.x, p.y);
                } }
        }

        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            spacing: 12

            // ---- Das Bild
            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true
                radius: F.ecke; color: F.karte; border.color: bild.activeFocus ? Qt.alpha(F.akzent, .6) : F.linie
                Kacheln { id: bild; anchors { fill: parent; margins: 6 } fenster: w; menue: menue }
                Column {
                    visible: w.s.leer
                    anchors.centerIn: parent
                    width: Math.min(360, parent.width - 40)
                    spacing: 12
                    Z { anchors.horizontalCenter: parent.horizontalCenter; width: 46; height: 46; strich: 1.2; farbe: F.akzentwort; zeichen: w.platte ? "platte" : w.seite === "ram" ? "gitter" : "chip" }
                    T { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; color: F.neben; font.pixelSize: 14
                        text: w.platte ? (w.s.misst ? "Gleich siehst du, was deinen Platz füllt." : "Hier ist nichts, das Platz braucht.") : w.seite === "cpu" ? "Dein Prozessor hat gerade fast nichts zu tun." : "Gleich siehst du, was läuft." }
                }
            }

            // ---- Die rechte Seite
            Rectangle {
                Layout.preferredWidth: w.width < 900 ? 238 : 290; Layout.fillHeight: true
                radius: F.ecke; color: F.karte; border.color: F.linie
                Flickable {
                    anchors { fill: parent; margins: 1; bottomMargin: korb.visible ? korb.height + 1 : 1 }
                    contentHeight: (w.a ? angaben.implicitHeight : liste.implicitHeight) + 32
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds

                    ColumnLayout {      // nichts gewählt: die Größten
                        id: liste
                        visible: !w.a
                        x: 15; y: 15; width: parent.width - 30
                        spacing: 4
                        Zeilentext { text: w.platte ? "Einen Blick wert" : "Die größten Fresser"; font.pixelSize: 16; font.weight: Font.DemiBold }
                        Zeilentext { Layout.bottomMargin: 6; color: F.neben; font.pixelSize: 13; text: w.platte ? "Große Dateien und Dinge, die du meist nicht brauchst." : w.seite === "ram" ? "So viel Arbeitsspeicher brauchen deine Programme." : "So sehr beschäftigen deine Programme den Prozessor." }
                        Repeater {
                            model: D.groesste
                            Rectangle {
                                id: g
                                required property var model
                                Layout.fillWidth: true
                                implicitHeight: 44
                                radius: F.klein
                                color: gm.containsMouse || activeFocus ? F.kartenhauch : "transparent"
                                activeFocusOnTab: true
                                Accessible.role: Accessible.Button
                                Accessible.name: model.name + ", " + model.text
                                Accessible.onPressAction: nimm()
                                Keys.onReturnPressed: nimm()
                                function nimm() { w.platte ? D.zeigeStelle(model.id) : D.waehle(model.id); }
                                Rectangle {
                                    visible: !gb.visible
                                    x: 8; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; radius: F.klein; color: Qt.alpha(g.model.farbe, .2)
                                    Z { anchors.centerIn: parent; zeichen: w.platte ? (g.model.ordner ? "ordner" : "blatt") : "fenster"; farbe: g.model.farbe }
                                }
                                Image { id: gb; visible: g.model.bild !== ""; x: 8; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; source: g.model.bild; sourceSize: Qt.size(48, 48); smooth: true; mipmap: true }
                                T { x: 45; y: g.model.wo ? 6 : 14; width: gt.x - x - 6; text: g.model.name; elide: Text.ElideMiddle }
                                T { visible: g.model.wo !== ""; x: 45; y: 23; width: gt.x - x - 6; text: g.model.wo; color: F.neben; font.pixelSize: 12 }
                                T { id: gt; anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } text: g.model.text; font.weight: Font.DemiBold }
                                MouseArea { id: gm; anchors.fill: parent; hoverEnabled: true; onClicked: g.nimm() }
                            }
                        }
                        Zeilentext { visible: D.groesste.count === 0; color: F.neben; text: w.platte ? (w.s.misst ? "Kommt gleich …" : "Hier ist alles schön klein.") : "Gerade nichts." }
                        Zeilentext { visible: w.platte && w.s.gesperrt > 0 && !w.s.misst; Layout.topMargin: 8; color: F.neben; font.pixelSize: 13; text: w.s.gesperrt === 1 ? "Einen Ordner darf nur das System lesen. Er fehlt im Bild." : w.s.gesperrt + " Ordner darf nur das System lesen. Sie fehlen im Bild." }
                    }

                    ColumnLayout {      // die gewählte Kachel
                        id: angaben
                        visible: !!w.a
                        readonly property var a: w.a || ({ name: "", gross: "", zeilen: [], teile: [], bild: "", farbe: "gray", hinweis: "", schutz: "", pfad: "", id: "" })
                        readonly property bool vorgemerkt: w.marken.ids.includes(a.id)
                        x: 15; y: 15; width: parent.width - 30
                        spacing: 8
                        RowLayout {
                            spacing: 12
                            Image { visible: angaben.a.bild !== ""; Layout.preferredWidth: 40; Layout.preferredHeight: 40; source: angaben.a.bild; sourceSize: Qt.size(48, 48); smooth: true; mipmap: true }
                            Rectangle {
                                visible: angaben.a.bild === ""
                                implicitWidth: 40; implicitHeight: 40; radius: F.klein + 1; color: Qt.alpha(angaben.a.farbe, .2)
                                Z { anchors.centerIn: parent; width: 24; height: 24; farbe: angaben.a.farbe; zeichen: w.platte ? (angaben.a.ordner ? "ordner" : "blatt") : angaben.a.system ? "zahnrad" : "fenster" }
                            }
                            Zeilentext { text: angaben.a.name; font.pixelSize: 16; font.weight: Font.DemiBold; wrapMode: Text.WrapAnywhere; maximumLineCount: 3; elide: Text.ElideRight }
                            Taster { Layout.alignment: Qt.AlignTop; hoehe: 28; zeichen: "zu"; hilfe: "Auswahl aufheben (Esc)"; onClicked: D.waehle("") }
                        }
                        T { text: angaben.a.gross; font.pixelSize: 24; font.weight: Font.Bold }
                        Repeater {
                            model: angaben.a.zeilen
                            RowLayout {
                                required property var modelData
                                T { text: modelData[0]; color: F.neben }
                                T { Layout.fillWidth: true; horizontalAlignment: Text.AlignRight; text: modelData[1] }
                            }
                        }
                        Zeilentext { visible: w.bastler && !!angaben.a.pfad; text: angaben.a.pfad || ""; color: F.neben; font.pixelSize: 12; wrapMode: Text.WrapAnywhere }
                        Rectangle {
                            visible: warum.text !== ""
                            Layout.fillWidth: true
                            implicitHeight: warum.implicitHeight + 20
                            radius: F.klein; color: Qt.alpha(F.akzent, .13)
                            Zeilentext { id: warum; x: 11; y: 10; width: parent.width - 22; text: angaben.a.hinweis || (w.platte ? angaben.a.schutz : "") || "" }
                        }

                        // Knöpfe für Dateien
                        Knopf { visible: w.platte && !!angaben.a.hinein; Layout.fillWidth: true; Layout.topMargin: 4; text: "Hineinsehen"; betont: true; onClicked: D.hinein(angaben.a.id) }
                        Knopf { visible: w.platte; Layout.fillWidth: true; text: "In „Dateien“ zeigen"; onClicked: D.zeigeInDateien(angaben.a.id) }
                        Knopf { visible: w.platte && !angaben.a.schutz; Layout.fillWidth: true; text: angaben.vorgemerkt ? "Doch behalten" : w.marken.zahl ? "Auch vormerken" : "Zum Wegwerfen vormerken"; onClicked: D.merke(angaben.a.id) }

                        // Knöpfe für Programme
                        Knopf { visible: !w.platte && !!angaben.a.fenster; Layout.fillWidth: true; Layout.topMargin: 4; text: "Zum Fenster"; onClicked: D.zumFenster(angaben.a.id) }
                        Knopf { visible: !w.platte && !angaben.a.system && !angaben.a.haengt; Layout.fillWidth: true; text: "Beenden"; betont: true; onClicked: frage.auf_(angaben.a, false) }
                        Knopf { visible: !w.platte && !!angaben.a.haengt; Layout.fillWidth: true; text: "Sofort beenden"; betont: true; rot: true; onClicked: frage.auf_(angaben.a, true) }

                        T { visible: angaben.a.teile.length > 0; Layout.topMargin: 6; text: "Vorgänge"; font.weight: Font.DemiBold }
                        Repeater {
                            model: angaben.a.teile
                            RowLayout {
                                id: tl
                                required property var modelData
                                spacing: 6
                                T { text: tl.modelData.nr; color: F.neben; font.pixelSize: 12; Layout.preferredWidth: 46 }
                                T { Layout.fillWidth: true; text: tl.modelData.zeile; font.pixelSize: 12; elide: Text.ElideMiddle }
                                T { text: tl.modelData.text; font.pixelSize: 12 }
                                Taster { visible: tl.modelData.meins; hoehe: 22; zeichen: "zu"; hilfe: "Diesen Vorgang beenden (mit Umschalt sofort)"
                                    TapHandler { acceptedModifiers: Qt.ShiftModifier; onTapped: D.beendeTeil(angaben.a.id, tl.modelData.nr, true) }
                                    TapHandler { acceptedModifiers: Qt.NoModifier; onTapped: D.beendeTeil(angaben.a.id, tl.modelData.nr, false) } }
                            }
                        }
                    }
                }

                // Vorgemerktes
                Rectangle {
                    id: korb
                    visible: w.platte && w.marken.zahl > 0
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 1 }
                    height: kn.implicitHeight + 26
                    radius: F.ecke; color: Qt.tint(F.karte, Qt.alpha("#e5484d", .14))
                    ColumnLayout {
                        id: kn
                        x: 14; y: 13; width: parent.width - 28
                        spacing: 8
                        T { text: (w.marken.zahl === 1 ? "1 Ding" : w.marken.zahl + " Dinge") + " vorgemerkt, " + w.marken.summe; font.weight: Font.DemiBold }
                        T { Layout.fillWidth: true; text: w.marken.namen.join(", "); color: F.neben; font.pixelSize: 13; wrapMode: Text.WrapAnywhere; maximumLineCount: 2 }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8
                            Knopf { Layout.fillWidth: true; rot: true; betont: true; enabled: !w.marken.wirft; text: w.marken.wirft ? "Moment …" : "In den Papierkorb"; onClicked: w.wirfWeg() }
                            Knopf { text: "Behalten"; onClicked: D.vergissMarken() }
                        }
                    }
                }
            }
        }

        // ---- Was die Farben bedeuten
        Item {
            id: fuss
            visible: w.platte && w.height > 520
            Layout.fillWidth: true
            implicitHeight: 18
            clip: true
            Row {
                id: legende
                height: parent.height
                spacing: 12
                Repeater {
                    model: w.s.arten
                    Row {
                        required property var modelData
                        height: legende.height
                        spacing: 6
                        Rectangle { width: 11; height: 11; radius: 4; color: modelData.farbe; anchors.verticalCenter: parent.verticalCenter }
                        T { text: modelData.name; color: F.neben; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
                    }
                }
                Row {
                    height: legende.height
                    spacing: 6
                    Rectangle { width: 16; height: 11; radius: 4; color: "transparent"; border.color: F.neben; clip: true; anchors.verticalCenter: parent.verticalCenter; Image { anchors.fill: parent; anchors.margins: 1; fillMode: Image.Tile; source: "image://datei/schraffur/" + F.hex(F.neben) } }
                    T { text: "meist entbehrlich"; color: F.neben; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
                }
            }
            T { visible: legende.width + width + 20 < fuss.width; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: "Doppelklick: hineinsehen · Leertaste: vormerken"; color: F.neben; font.pixelSize: 13 }
        }
    }

    Menuekarte { id: menue }
    Hinweis { id: hinweis; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 26 } }
    Tafel {
        id: frage
        property var a: ({ name: "", id: "" })
        property bool sofort: false
        function auf_(x, s) { a = x; sofort = s; open(); ja.forceActiveFocus(); }
        titel: sofort ? "Sofort beenden?" : "Beenden?"
        width: Math.min(420, w.width - 40)
        onZu: bild.forceActiveFocus()
        contentItem: ColumnLayout {
            spacing: 16
            Zeilentext { Layout.topMargin: 36; font.pixelSize: 14
                text: frage.sofort ? "„" + frage.a.name + "“ wird ohne Nachfrage geschlossen. Was du darin nicht gespeichert hast, ist weg."
                    : frage.a.fenster ? "Rastona schließt „" + frage.a.name + "“. Hast du etwas nicht gespeichert, fragt das Programm meist noch einmal nach." : "„" + frage.a.name + "“ hat kein Fenster und fragt deshalb nicht nach. Was es gerade tut, bricht ab." }
            RowLayout {
                spacing: 8
                Item { Layout.fillWidth: true }
                Knopf { text: "Abbrechen"; onClicked: frage.close() }
                Knopf { id: ja; text: "Beenden"; betont: true; rot: frage.sofort; onClicked: { D.beende(frage.a.id, frage.sofort); frage.close(); } }
            }
        }
    }
}
