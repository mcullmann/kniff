import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

// Win+V: feste Texte und Kopiertes. Eine Ziffer, Klick oder Eingabe fügt dort ein, wo man gerade schreibt.
FocusScope {
    id: feld
    readonly property string art: R.werte["ablage.anzeige"]
    readonly property bool kacheln: art === "kacheln"
    readonly property int spalten: kacheln ? 3 : 1
    readonly property int zeilenhoehe: kacheln ? 118 : art === "gross" ? 92 : 46
    readonly property int breite: kacheln ? 660 : 560
    readonly property int hoehe: 28 + kopf.implicitHeight + 8 + Math.max(1, Math.min(Math.ceil(gitter.count / spalten), Math.floor((kacheln ? 3 : art === "gross" ? 6 : 9)))) * zeilenhoehe
        + (vorschau.visible ? vorschau.height + 8 : 0) + 8 + fuss.implicitHeight
    property int wahl: 0
    // Kopiert jemand etwas, während die Liste offen ist, wird sie neu gelesen.
    property int stand: 0
    readonly property var zeilen: { stand; return JSON.parse(K.sucheAblage(suche.text)); }
    readonly property var gewaehlt: zeilen[wahl] || null
    onZeilenChanged: wahl = Math.max(0, Math.min(wahl, zeilen.length - 1))

    Ansage { an: feld.visible; text: feld.gewaehlt ? feld.gewaehlt.name || (feld.gewaehlt.bild ? "Bild" : feld.gewaehlt.text.slice(0, 200)) : "" }
    Connections {
        target: K
        function onAblageGeaendert() { feld.stand++; }
        function onAblageWeiter() { feld.gehe(1, true); }
        function onAblageNimm() { feld.nimm(feld.gewaehlt); }
    }

    // Geht die Liste unter der ruhenden Maus auf, wählt das noch nichts aus: Erst eine Bewegung zählt.
    property point mausort: K.mausort()
    property bool maus: false
    function bewegt() {
        const p = K.mausort();
        maus = maus || Math.abs(p.x - mausort.x) + Math.abs(p.y - mausort.y) > 3;
        return maus;
    }

    function nimm(z) { if (z) K.fuegeEin(z.id); }
    function gehe(schritt, rundum) {
        const n = zeilen.length;
        if (!n) return;
        wahl = rundum ? (wahl + schritt + n) % n : Math.max(0, Math.min(n - 1, wahl + schritt));
        gitter.positionViewAtIndex(wahl, GridView.Contain);
    }
    function pfeil(taste) {
        if (taste === Qt.Key_Down) gehe(spalten, spalten === 1);
        else if (taste === Qt.Key_Up) gehe(-spalten, spalten === 1);
        else if (taste === Qt.Key_PageDown) gehe(9, false);
        else if (taste === Qt.Key_PageUp) gehe(-9, false);
        else return false;
        return true;
    }

    focus: true
    Keys.onPressed: e => {
        if (suche.activeFocus) return;      // dort gehören die Tasten zum Schreiben
        const nummer = Worte.ziffer(e);
        e.accepted = true;
        if (pfeil(e.key)) return;
        if (e.key === Qt.Key_F && e.modifiers & Qt.ControlModifier || e.key === Qt.Key_Tab) suche.forceActiveFocus();
        else if (e.modifiers & (Qt.MetaModifier | Qt.ControlModifier | Qt.AltModifier)) e.accepted = false;
        else if (nummer >= 1 && nummer <= 9) nimm(zeilen.find(z => z.platz === nummer));
        else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) nimm(gewaehlt);
        else if (e.key === Qt.Key_Right) gehe(1, true);
        else if (e.key === Qt.Key_Left) gehe(-1, true);
        else if (e.key === Qt.Key_Home) gehe(-zeilen.length, false);
        else if (e.key === Qt.Key_End) gehe(zeilen.length, false);
        else if (e.key === Qt.Key_Q && gewaehlt) K.zeigeCode(gewaehlt.id);
        else if (e.key === Qt.Key_F && gewaehlt) K.hefteAblage(gewaehlt.id);
        else if (e.key === Qt.Key_Delete && gewaehlt && !gewaehlt.fest) K.vergissAblage(gewaehlt.id);
        else e.accepted = false;
    }

    RowLayout {
        id: kopf
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
        spacing: 12
        Ueberschrift { text: "Alles Kopierte" }
        Item { Layout.fillWidth: true }
        Eingabe {
            id: suche
            visible: K.ablage.count > 0
            Layout.preferredWidth: 230
            font.pixelSize: 14
            topPadding: 6; bottomPadding: 6
            placeholderText: "Suchen (Tab)"
            Accessible.name: "In der Zwischenablage suchen"
            onTextChanged: feld.wahl = 0
            Keys.onPressed: e => {
                e.accepted = true;
                if (feld.pfeil(e.key)) return;
                if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) feld.nimm(feld.gewaehlt);
                else if (e.key === Qt.Key_Tab) gitter.forceActiveFocus();
                else if (e.key === Qt.Key_Escape && text !== "") text = "";
                else e.accepted = false;
            }
        }
    }

    GridView {
        id: gitter
        anchors { left: parent.left; right: parent.right; top: kopf.bottom; bottom: vorschau.visible ? vorschau.top : fuss.top; leftMargin: 12; rightMargin: 12; topMargin: 8; bottomMargin: 8 }
        focus: true
        clip: true
        interactive: contentHeight > height
        keyNavigationEnabled: false
        cellWidth: Math.floor(width / feld.spalten)
        cellHeight: feld.zeilenhoehe
        model: feld.zeilen
        delegate: Item {
            id: zeile
            required property var modelData
            required property int index
            readonly property bool bild: modelData.bild !== ""
            readonly property bool hell: feld.wahl === index
            width: gitter.cellWidth
            height: gitter.cellHeight
            Accessible.role: Accessible.Button
            Accessible.name: (modelData.platz ? modelData.platz + ": " : "") + (modelData.name || (bild ? "Bild" : modelData.text))
            Accessible.onPressAction: feld.nimm(modelData)
            Rectangle {
                anchors { fill: parent; rightMargin: feld.kacheln ? 6 : 0; bottomMargin: feld.kacheln ? 6 : 4 }
                radius: Thema.kaertchen
                color: zeile.hell ? Qt.alpha(Thema.akzent, .28) : Qt.alpha(Thema.text, .05)
                border.width: zeile.modelData.fest ? 1 : 0
                border.color: Qt.alpha(Thema.akzent, .7)
                MouseArea {
                    id: zeiger
                    anchors.fill: parent
                    hoverEnabled: true
                    onPositionChanged: if (feld.bewegt()) feld.wahl = zeile.index
                    onClicked: feld.nimm(zeile.modelData)
                }
                Taste {
                    id: ziffer
                    x: 8
                    y: feld.kacheln ? 8 : (parent.height - height) / 2
                    text: zeile.modelData.platz || "·"
                    schrift: Thema.text
                }
                Schrift {
                    id: name
                    visible: zeile.modelData.name !== ""
                    anchors { left: ziffer.right; leftMargin: 12 }
                    y: feld.art === "liste" ? (parent.height - height) / 2 : 9
                    width: Math.min(implicitWidth, feld.art === "liste" ? 170 : parent.width - x - knoepfe.width - 8)
                    text: zeile.modelData.name
                    textFormat: Text.PlainText
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }
                Schrift {
                    visible: !zeile.bild
                    readonly property bool daneben: feld.art === "liste" && name.visible
                    x: feld.kacheln ? 10 : daneben ? name.x + name.width + 12 : ziffer.x + ziffer.width + 12
                    y: feld.kacheln ? 40 : feld.art === "liste" ? (parent.height - height) / 2 : name.visible ? 32 : 10
                    width: parent.width - x - (feld.kacheln ? 10 : knoepfe.width + 8)
                    height: feld.art === "liste" ? implicitHeight : parent.height - y - 6
                    text: feld.art === "liste" ? zeile.modelData.text.slice(0, 200).replace(/\s+/g, " ") : zeile.modelData.text
                    textFormat: Text.PlainText
                    color: name.visible ? Thema.neben : Thema.text
                    wrapMode: feld.art === "liste" ? Text.NoWrap : Text.Wrap
                    maximumLineCount: feld.art === "liste" ? 1 : name.visible && !feld.kacheln ? 2 : 3
                    elide: Text.ElideRight
                    clip: true
                }
                Image {
                    visible: zeile.bild
                    x: feld.kacheln ? 10 : ziffer.x + ziffer.width + 12
                    y: feld.kacheln ? 40 : 4
                    width: parent.width - x - 10
                    height: parent.height - y - 4
                    source: zeile.bild ? K.ganz(zeile.modelData.bild) : ""
                    sourceSize.height: 240
                    fillMode: Image.PreserveAspectFit
                    horizontalAlignment: Image.AlignLeft
                    cache: false
                }
                Row {
                    id: knoepfe
                    anchors { right: parent.right; rightMargin: 6 }
                    y: feld.kacheln ? 5 : (parent.height - height) / 2
                    Bildknopf {
                        visible: !zeile.bild
                        opacity: zeile.hell || zeile.modelData.fest ? 1 : 0
                        bild: "nadel"; groesse: 16; padding: 6
                        farbe: zeile.modelData.fest ? Qt.tint(Thema.text, Qt.alpha(Thema.akzent, .5)) : Thema.text
                        text: zeile.modelData.fest ? "Nicht mehr festhalten (F)" : "Festhalten: bleibt immer auf seiner Ziffer (F)"
                        onClicked: K.hefteAblage(zeile.modelData.id)
                    }
                    Bildknopf {
                        visible: !zeile.bild
                        opacity: zeile.hell ? 1 : 0
                        bild: "handy"; groesse: 16; padding: 6
                        text: "Als QR-Code fürs Handy (Q)"
                        onClicked: K.zeigeCode(zeile.modelData.id)
                    }
                }
            }
        }
        Schrift {
            visible: gitter.count === 0
            width: parent.width
            wrapMode: Text.WordWrap
            text: suche.text ? "Dazu finde ich nichts." : "Hier ist noch nichts. Kopiere etwas mit Strg+C."
        }
    }

    // Der markierte Eintrag, wie er wirklich aussieht: mit Zeilen und als größeres Bild.
    Rectangle {
        id: vorschau
        visible: feld.art === "liste" && feld.gewaehlt !== null
        anchors { left: parent.left; right: parent.right; bottom: fuss.top; leftMargin: 12; rightMargin: 12; bottomMargin: 8 }
        height: 96
        radius: Thema.kaertchen
        color: "transparent"
        border.width: 1
        border.color: Qt.alpha(Thema.text, .15)
        Schrift {
            anchors { fill: parent; margins: 8 }
            visible: !!feld.gewaehlt && feld.gewaehlt.bild === ""
            text: visible ? feld.gewaehlt.text : ""
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
            font.pixelSize: 13
            maximumLineCount: 4
            elide: Text.ElideRight
        }
        Image {
            anchors { fill: parent; margins: 6 }
            visible: !!feld.gewaehlt && feld.gewaehlt.bild !== ""
            source: visible ? K.ganz(feld.gewaehlt.bild) : ""
            fillMode: Image.PreserveAspectFit
            cache: false
        }
    }

    RowLayout {
        id: fuss
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 12; rightMargin: 12; bottomMargin: 12 }
        spacing: 6
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            opacity: .8
            text: K.ablage.count === 0 ? "Texte, die du oft brauchst, kannst du fest ablegen." : "Ziffer: einfügen. F: festhalten. Q: fürs Handy."
        }
        Knopf { bild: "nadel"; text: "Feste Texte …"; onClicked: { K.klappe_zu(); K.tue("einstellungen-ablage"); } }
        Bildknopf { visible: feld.zeilen.some(z => !z.fest); bild: "muell"; groesse: 16; text: "Kopiertes vergessen, Festes bleibt"; onClicked: K.leereAblage() }
    }
}
