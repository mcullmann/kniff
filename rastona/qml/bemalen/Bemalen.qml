import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Window
import QtQuick.Layouts
import Rastona.Bemalen
import "../dateien"

// Das Fenster „Bemalen“: links die Werkzeuge, oben Farbe und Dicke, in der Mitte das Bild.
Window {
    id: w
    readonly property var s: D.stand
    readonly property var v: D.werte
    readonly property bool bastler: v.bastler
    readonly property var werkzeug: D.werkzeuge.find(x => x.id === v.werkzeug) || { name: "", hilfe: "" }
    readonly property string art: s.gewaehlt || v.werkzeug      // worauf sich Farbe und Dicke beziehen
    readonly property string farbe: art === "marker" ? v.markerfarbe : v.farbe
    readonly property bool schneidet: v.werkzeug === "schnitt"
    readonly property bool tippt: !!D.tippt
    property bool fertig: false
    title: s.da ? (s.geaendert ? "• " : "") + s.name + " – Bemalen" : "Bemalen"
    minimumWidth: 720; minimumHeight: 480
    color: F.rahmen
    Component.onCompleted: {
        const f = D.frei, titel = 34;
        width = Math.min(v.fenster[0], f.width - 20);
        height = Math.min(v.fenster[1], f.height - titel - 6, Screen.height - 80);
        x = f.x + (f.width - width) / 2;
        y = f.y + titel + Math.max(0, (f.height - titel - height) / 2 - 10);
        show();
        raise();
        requestActivate();
    }
    onClosing: e => {
        D.schreibeFertig(true);
        if (s.geaendert && !fertig) { e.accepted = false; frage.open(); ja.forceActiveFocus(); return; }
        if (visibility === Window.Windowed && height < Screen.desktopAvailableHeight - 90) D.setze("fenster", [width, height]);
        Qt.quit();
    }
    Connections {
        target: D
        function onMeldung(text, zurueck) { hinweis.zeige(text, zurueck); }
        function onTipptGeaendert() {
            const t = D.tippt;
            if (t && !feld.schreibt) { feld.text = t.text; feld.schreibt = true; feld.forceActiveFocus(); feld.cursorPosition = feld.length; }
            else if (!t && feld.schreibt) { feld.schreibt = false; flaeche.forceActiveFocus(); }
        }
    }

    readonly property bool frei: !tippt && !frage.visible && !hex.activeFocus
    Shortcut { enabled: w.frei; sequence: "Esc"; onActivated: if (!D.brichAb()) w.close() }
    Shortcut { enabled: w.frei; sequence: "Ctrl+Z"; onActivated: D.nimmZurueck() }
    Shortcut { enabled: w.frei; sequences: ["Ctrl+Y", "Ctrl+Shift+Z"]; onActivated: D.wiederhole() }
    Shortcut { enabled: !frage.visible; sequence: "Ctrl+S"; onActivated: D.speichere() }
    Shortcut { enabled: w.frei; sequence: "Ctrl+C"; onActivated: D.kopiere() }
    Shortcut { enabled: w.frei; sequence: "Ctrl+V"; onActivated: D.fuegeEin() }
    Shortcut { enabled: w.frei; sequence: "Ctrl+O"; onActivated: D.oeffneWahl() }
    Shortcut { sequences: ["Ctrl+W", "Ctrl+Q"]; onActivated: w.close() }
    Shortcut { enabled: w.frei; sequences: ["Del", "Backspace"]; onActivated: D.loesche() }
    Shortcut { enabled: w.frei && w.schneidet; sequences: ["Return", "Enter"]; onActivated: D.schnittFertig() }
    Shortcut { enabled: w.frei; sequences: ["Ctrl++", "Ctrl+="]; onActivated: D.vergroessere(1.25, flaeche.width / 2, flaeche.height / 2) }
    Shortcut { enabled: w.frei; sequence: "Ctrl+-"; onActivated: D.vergroessere(.8, flaeche.width / 2, flaeche.height / 2) }
    Shortcut { enabled: w.frei; sequence: "Ctrl+0"; onActivated: D.vergroessere(0, 0, 0) }
    Repeater {
        model: D.werkzeuge
        Item {
            required property var modelData
            Shortcut { enabled: w.frei && w.s.da; sequence: modelData.taste; onActivated: D.nimmWerkzeug(modelData.id) }
        }
    }

    Rectangle {
        width: parent.width; height: 150
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.alpha(F.akzent, F.dunkel ? .16 : .12) }
            GradientStop { position: 1; color: Qt.alpha(F.akzent, 0) }
        }
    }

    // ---- Oben: Farbe und Dicke, rechts das Fertigmachen
    RowLayout {
        id: oben
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12; bottomMargin: 0 }
        height: 40
        spacing: 6
        enabled: w.s.da
        opacity: enabled ? 1 : .45
        Taster { hoehe: 38; zeichen: "widerruf"; hilfe: "Rückgängig (Strg+Z)"; enabled: w.s.zurueck; onClicked: D.nimmZurueck() }
        Taster { hoehe: 38; zeichen: "wiederholen"; hilfe: "Wiederholen (Strg+Y)"; enabled: w.s.vor; onClicked: D.wiederhole() }
        Rectangle { implicitWidth: 1; implicitHeight: 24; color: F.linie; Layout.leftMargin: 4; Layout.rightMargin: 4 }

        Row {       // Farben
            visible: !w.schneidet && w.art !== "verdecken"
            spacing: 2
            Repeater {
                model: D.toene
                AbstractButton {
                    id: fk
                    required property string modelData
                    readonly property bool an: w.farbe === modelData
                    implicitWidth: 28; implicitHeight: 38
                    focusPolicy: Qt.NoFocus
                    hoverEnabled: true
                    Accessible.name: "Farbe " + modelData
                    onClicked: D.setze("farbe", modelData)
                    background: Item {
                        Rectangle { anchors.centerIn: parent; width: 28; height: 28; radius: 14; color: "transparent"; border.width: 2; border.color: F.akzent; visible: fk.an }
                        Rectangle { anchors.centerIn: parent; width: fk.hovered && !fk.an ? 23 : 20; height: width; radius: width / 2; color: fk.modelData; border.color: Qt.alpha(F.text, .3); Behavior on width { NumberAnimation { duration: F.dauer / 2; easing.type: Easing.InOutQuad } } }
                    }
                }
            }
        }
        Feld {
            id: hex
            visible: w.bastler && !w.schneidet && w.art !== "verdecken" && w.width > 960
            Layout.preferredWidth: 82
            leftPadding: 8; rightPadding: 6
            maximumLength: 7
            text: w.farbe
            validator: RegularExpressionValidator { regularExpression: /#[0-9a-fA-F]{6}/ }
            Accessible.name: "Eigene Farbe"
            onAccepted: { D.setze("farbe", text); text = Qt.binding(() => w.farbe); flaeche.forceActiveFocus(); }
            Keys.onEscapePressed: { text = Qt.binding(() => w.farbe); flaeche.forceActiveFocus(); }
        }
        Rectangle { visible: !w.schneidet && w.art !== "verdecken"; implicitWidth: 1; implicitHeight: 24; color: F.linie; Layout.leftMargin: 4; Layout.rightMargin: 4 }
        Row {       // Dicke
            visible: !w.schneidet
            spacing: 2
            Repeater {
                model: D.staerken
                AbstractButton {
                    id: dk
                    required property var modelData
                    implicitWidth: 36; implicitHeight: 38
                    focusPolicy: Qt.NoFocus
                    hoverEnabled: true
                    Accessible.name: modelData.name
                    onClicked: D.setze("staerke", modelData.wert)
                    background: Rectangle {
                        radius: F.klein
                        color: w.v.staerke === dk.modelData.wert ? F.wahl : Qt.alpha(F.text, dk.hovered ? .09 : 0)
                        Rectangle { anchors.centerIn: parent; width: 5 + dk.modelData.wert * 1.3; height: width; radius: width / 2; color: F.text }
                    }
                    Erklaerung { visible: dk.hovered && !dk.down; text: dk.modelData.name }
                }
            }
        }
        Taster { visible: w.bastler && !w.schneidet; hoehe: 38; zeichen: "regler"; hilfe: "Genauer einstellen"; an: genau.visible; onClicked: genau.visible ? genau.close() : genau.open()
            Popup {
                id: genau
                focus: true
                onClosed: flaeche.forceActiveFocus()
                closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                y: parent.height + 6; width: 290; padding: 16
                background: Rectangle { radius: F.ecke; color: F.karte; border.color: F.linie; Schatten { ecke: F.ecke; lagen: 9; tief: 5; staerke: 1.7 } }
                contentItem: ColumnLayout {
                    spacing: 10
                    RowLayout { T { text: "Dicke"; Layout.preferredWidth: 78 } Regler { Layout.fillWidth: true; from: 1; to: 40; stepSize: 1; value: w.v.staerke; onMoved: D.setze("staerke", value) } T { text: w.v.staerke; Layout.preferredWidth: 44; horizontalAlignment: Text.AlignRight } }
                    RowLayout { T { text: "Deckkraft"; Layout.preferredWidth: 78 } Regler { Layout.fillWidth: true; from: 10; to: 100; stepSize: 5; value: w.v.deckung; onMoved: D.setze("deckung", value) } T { text: w.v.deckung + " %"; Layout.preferredWidth: 44; horizontalAlignment: Text.AlignRight } }
                    Repeater {
                        model: [["doppelt", "Pfeil mit zwei Spitzen"], ["kasten", "Text in einem farbigen Kasten"], ["fuellen", "Rahmen und Kreise ausfüllen"]]
                        RowLayout {
                            required property var modelData
                            T { Layout.fillWidth: true; text: modelData[1] }
                            Schalter { an: w.v[modelData[0]]; onGeklickt: D.setze(modelData[0], !w.v[modelData[0]]) }
                        }
                    }
                }
            }
        }
        Taster { visible: w.schneidet; hoehe: 38; zeichen: "haken"; wort: "Fertig"; betont: true; hilfe: "Eingabetaste"; onClicked: D.schnittFertig() }
        Taster { visible: w.schneidet; hoehe: 38; wort: "Ganzes Bild"; onClicked: D.schnittGanz() }
        Item { Layout.fillWidth: true }
        Taster { visible: w.s.gewaehlt !== ""; hoehe: 38; zeichen: "muell"; hilfe: "Löschen (Entf)"; onClicked: D.loesche() }
        Taster { hoehe: 38; zeichen: "kopieren"; wort: w.width > 900 ? "Kopieren" : ""; hilfe: "Das bemalte Bild kopieren (Strg+C)"; onClicked: D.kopiere() }
        Taster { hoehe: 38; zeichen: "sichern"; wort: "Speichern"; betont: true; hilfe: "Neben dem Original speichern (Strg+S)"; onClicked: D.speichere() }
        Taster { id: mehr; visible: w.bastler; hoehe: 38; zeichen: "mehr"; hilfe: "Weitere Wege zu speichern"
            onClicked: { const p = mapToItem(null, 0, height + 5); menue.zeige([{ name: "In einen anderen Ordner …", zeichen: "ordner", tu: () => D.speichereUnter() }, { name: "Original ersetzen", zeichen: "neustart", aus: !w.s.original, tu: () => D.ersetzeOriginal() },
                { trenner: true }, { name: "Anderes Bild öffnen …", zeichen: "bild", taste: "Strg+O", tu: () => D.oeffneWahl() }], p.x, p.y); } }
    }

    // ---- Links: die Werkzeuge
    Rectangle {
        id: links
        anchors { left: parent.left; top: oben.bottom; bottom: parent.bottom; margins: 12 }
        width: 96
        radius: F.ecke; color: F.karte; border.color: F.linie
        Flickable {
            anchors { fill: parent; margins: 6 }
            contentHeight: spalte.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Column {
                id: spalte
                width: parent.width
                spacing: 2
                Repeater {
                    model: D.werkzeuge
                    AbstractButton {
                        id: wk
                        required property var modelData
                        readonly property bool an: w.s.da && w.v.werkzeug === modelData.id
                        width: spalte.width
                        height: Math.max(46, Math.min(62, (links.height - 12) / D.werkzeuge.length - 2))
                        enabled: w.s.da
                        opacity: enabled ? 1 : .4
                        hoverEnabled: true
                        focusPolicy: Qt.TabFocus
                        Accessible.name: modelData.name
                        Accessible.role: Accessible.RadioButton
                        Accessible.checked: an
                        onClicked: D.nimmWerkzeug(modelData.id)
                        background: Rectangle {
                            radius: F.klein
                            color: Qt.alpha(F.akzent, wk.an ? 1 : 0)
                            border.width: wk.visualFocus ? 2 : 0; border.color: F.text
                            Behavior on color { ColorAnimation { duration: F.dauer / 2; easing.type: Easing.InOutQuad } }
                            Rectangle { anchors.fill: parent; radius: parent.radius; color: Qt.alpha(F.text, wk.an ? 0 : wk.down ? .15 : wk.hovered ? .08 : 0); Behavior on color { ColorAnimation { duration: F.dauer / 2; easing.type: Easing.InOutQuad } } }
                        }
                        contentItem: Item {
                            Z { anchors.horizontalCenter: parent.horizontalCenter; y: parent.height / 2 - 20; width: 22; height: 22; zeichen: wk.modelData.zeichen; farbe: wk.an ? F.akzenttext : F.text }
                            T { width: parent.width; y: parent.height / 2 + 5; horizontalAlignment: Text.AlignHCenter; text: wk.modelData.name; font.pixelSize: 12; color: wk.an ? F.akzenttext : F.text; font.weight: wk.an ? Font.DemiBold : Font.Normal }
                        }
                        Erklaerung { x: wk.width + 8; y: (wk.height - height) / 2; visible: wk.hovered && !wk.down; text: wk.modelData.hilfe + " (" + wk.modelData.taste + ")" }
                    }
                }
            }
        }
    }

    // ---- Das Bild
    Rectangle {
        id: tisch
        anchors { left: links.right; right: parent.right; top: oben.bottom; bottom: fuss.top; margins: 12; bottomMargin: 6 }
        radius: F.ecke
        color: Qt.tint(F.rahmen, Qt.alpha(F.text, F.dunkel ? .05 : .07))
        border.color: F.linie
        clip: true
        Blatt { id: blatt; anchors { fill: parent; margins: 1 } }
        MouseArea {
            id: flaeche
            anchors.fill: blatt
            visible: w.s.da
            focus: true
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton
            property string zeiger: ""
            property point griff
            cursorShape: pressedButtons & Qt.MiddleButton ? Qt.ClosedHandCursor
                : ({ kreuz: Qt.CrossCursor, text: Qt.IBeamCursor, hand: Qt.PointingHandCursor, schieben: Qt.SizeAllCursor, schraeg1: Qt.SizeFDiagCursor, schraeg2: Qt.SizeBDiagCursor, hoch: Qt.SizeVerCursor, quer: Qt.SizeHorCursor })[zeiger] ?? Qt.ArrowCursor
            onPressed: e => {
                forceActiveFocus();
                if (e.button === Qt.MiddleButton) griff = Qt.point(e.x, e.y);
                else D.druecke(e.x, e.y);
            }
            onPositionChanged: e => {
                if (pressedButtons & Qt.MiddleButton) { D.schiebe(e.x - griff.x, e.y - griff.y); griff = Qt.point(e.x, e.y); }
                else if (pressed) D.ziehe(e.x, e.y, (e.modifiers & Qt.ShiftModifier) !== 0);
                else zeiger = D.zeiger(e.x, e.y);
            }
            onReleased: e => { if (e.button === Qt.LeftButton) D.lasse(); }
            onCanceled: D.lasse()
            onDoubleClicked: e => D.doppelt(e.x, e.y)
            onWheel: e => {
                if (e.modifiers & Qt.ControlModifier) D.vergroessere(Math.pow(1.0015, e.angleDelta.y), e.x, e.y);
                else if (e.modifiers & Qt.ShiftModifier) D.schiebe(e.angleDelta.y / 2, 0);
                else D.schiebe(e.angleDelta.x / 2, e.angleDelta.y / 2);
            }
            Keys.onPressed: e => {
                const um = e.modifiers & Qt.ShiftModifier ? 10 : 1;
                const r = ({ [Qt.Key_Left]: [-um, 0], [Qt.Key_Right]: [um, 0], [Qt.Key_Up]: [0, -um], [Qt.Key_Down]: [0, um] })[e.key];
                if (r && w.s.gewaehlt !== "") { D.ruecke(r[0], r[1]); e.accepted = true; }
            }
        }
        Rectangle {     // Schreibfeld auf dem Bild
            visible: w.tippt
            x: feld.x - 7; y: feld.y - 4; width: feld.width + 14; height: feld.height + 8
            radius: 4
            color: feld.o.hell ? Qt.rgba(0, 0, 0, .55) : Qt.rgba(1, 1, 1, .72)
            border.width: 2; border.color: F.akzent
        }
        TextEdit {
            id: feld
            readonly property var o: D.tippt || ({ x: 0, y: 0, groesse: 20, farbe: "#000000", hell: false, text: "" })
            visible: w.tippt
            x: o.x + 1; y: o.y + 1
            width: Math.max(implicitWidth, 24)
            color: o.farbe
            selectByMouse: true
            selectionColor: F.akzent; selectedTextColor: F.akzenttext
            textFormat: TextEdit.PlainText
            font.family: F.d.schrift; font.weight: Font.Bold; font.pixelSize: Math.max(1, Math.round(o.groesse))
            property bool schreibt: false
            onTextChanged: if (schreibt) D.tippe(text)
            Keys.onEscapePressed: D.schreibeFertig(false)
            Keys.onPressed: e => {
                if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && !(e.modifiers & Qt.ShiftModifier)) { D.schreibeFertig(true); e.accepted = true; }
            }
        }
        DropArea {
            anchors.fill: parent
            onDropped: e => { if (e.hasUrls) { D.oeffne(String(e.urls[0])); e.accept(); } }
        }

        // Noch kein Bild
        ColumnLayout {
            visible: !w.s.da
            anchors.centerIn: parent
            width: Math.min(360, parent.width - 40)
            spacing: 10
            Z { Layout.alignment: Qt.AlignHCenter; width: 52; height: 52; strich: 1.1; zeichen: "stift"; farbe: F.akzentwort }
            T { Layout.fillWidth: true; Layout.bottomMargin: 6; horizontalAlignment: Text.AlignHCenter; text: "Was möchtest du bemalen?"; font.pixelSize: 20; font.weight: Font.DemiBold }
            Knopf { Layout.fillWidth: true; betont: true; text: "Bildschirmfoto machen"; onClicked: D.fotografiere() }
            Knopf { Layout.fillWidth: true; text: "Bild öffnen …"; onClicked: D.oeffneWahl() }
            Knopf { Layout.fillWidth: true; text: "Kopiertes Bild einfügen"; onClicked: D.fuegeEin() }
        }
    }

    // ---- Unten: was das Werkzeug tut
    Item {
        id: fuss
        anchors { left: links.right; right: parent.right; bottom: parent.bottom; leftMargin: 12; rightMargin: 12; bottomMargin: 8 }
        height: 26
        T { visible: w.s.da; anchors { left: parent.left; right: rechts.left; rightMargin: 12; verticalCenter: parent.verticalCenter } color: F.neben
            text: w.tippt ? "Eingabetaste: fertig · Umschalt + Eingabetaste: neue Zeile" : w.schneidet ? "Zieh an den Ecken oder markiere den Teil, der bleiben soll." : w.werkzeug.name + ": " + w.werkzeug.hilfe + "." }
        Row {
            id: rechts
            visible: w.s.da
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            spacing: 2
            T { anchors.verticalCenter: parent.verticalCenter; rightPadding: 10; text: w.s.masse; color: F.neben }
            Taster { hoehe: 26; zeichen: "klein"; hilfe: "Kleiner (Strg+-)"; enabled: !w.schneidet; onClicked: D.vergroessere(.8, flaeche.width / 2, flaeche.height / 2) }
            Taster { hoehe: 26; wort: w.s.zoom + " %"; hilfe: "Ganzes Bild zeigen (Strg+0)"; enabled: !w.s.passt; opacity: 1; onClicked: D.vergroessere(0, 0, 0) }
            Taster { hoehe: 26; zeichen: "neureiter"; hilfe: "Größer (Strg++)"; enabled: !w.schneidet; onClicked: D.vergroessere(1.25, flaeche.width / 2, flaeche.height / 2) }
        }
    }

    Menuekarte { id: menue }
    Hinweis { id: hinweis; anchors { horizontalCenter: tisch.horizontalCenter; bottom: fuss.top; bottomMargin: 24 } }
    Tafel {
        id: frage
        width: Math.min(440, w.width - 40)
        onZu: flaeche.forceActiveFocus()
        contentItem: ColumnLayout {
            spacing: 16
            T { text: "Noch nicht gespeichert"; font.pixelSize: 20; font.weight: Font.DemiBold }
            T { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 14; text: "Soll Rastona dein bemaltes Bild speichern?" }
            RowLayout {
                spacing: 8
                Knopf { text: "Nicht speichern"; onClicked: { w.fertig = true; frage.close(); w.close(); } }
                Item { Layout.fillWidth: true }
                Knopf { text: "Abbrechen"; onClicked: frage.close() }
                Knopf { id: ja; text: "Speichern"; betont: true; onClicked: { frage.close(); if (D.speichere()) w.close(); } }
            }
        }
    }
}
