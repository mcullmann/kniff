import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Templates as V

// Alle Rückfragen und Übersichten in einem Kasten: Frage, Eigenschaften, Programme, Tasten, Anmeldung
Popup {
    id: p
    property string art: ""
    property var f: ({})
    property string fehler: ""
    property bool beantwortet: false
    signal zu()
    property var befehle
    function auf(a, daten) { art = a; f = daten; fehler = ""; beantwortet = false; feld.text = daten.wert || ""; open(); if (daten.wert) feld.selectAll(); Qt.callLater(() => (feld.visible ? feld : lader.item && lader.item.erstes ? lader.item.erstes : ja.visible ? ja : inn).forceActiveFocus()); }
    function frage(d) { auf("frage", d); }
    function eigenschaften(uri) { auf("eigenschaften", { titel: "Eigenschaften", uri: uri, ja: "Fertig" }); }
    function programme(uris, mime, name) { auf("programme", { titel: "Womit soll „" + name + "“ aufgehen?", uris: uris, mime: mime }); }
    function tasten() { auf("tasten", { titel: "Tasten in „Dateien“", ja: "Fertig" }); }
    function anmeldung(a) {
        art = "";           // Fragt der andere Rechner gleich noch einmal, beginnt das Formular neu, ohne das falsche Passwort.
        auf("anmeldung", { zeichen: "schloss", titel: "Anmelden", text: a.text, a: a, ja: a.wahl ? "" : "Verbinden" });
        if (a.nochmal) fehler = "Name oder Passwort stimmt nicht. Versuch es noch einmal.";
    }
    function bestaetige() {
        if (art === "frage" && f.pruefe) { fehler = f.pruefe(feld.text.trim()); if (fehler) return; }
        else if (art === "frage" && f.tu) f.tu();
        else if (art === "anmeldung") { beantwortet = true; D.anmeldungFertig(lader.item.antwort()); }
        close();
    }
    onClosed: { if (art === "anmeldung" && !beantwortet) D.anmeldungFertig(null); art = ""; zu(); }

    parent: V.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(art === "tasten" ? 640 : art === "eigenschaften" && D.werte.bastler ? 860 : art === "frage" ? 420 : 470, parent ? parent.width - 40 : 400)
    padding: 24
    modal: true
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: F.dauer; easing.type: Easing.InOutQuad } NumberAnimation { property: "scale"; from: .94; to: 1; duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: F.dauer / 2; easing.type: Easing.InOutQuad } }
    V.Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, .38); Behavior on opacity { NumberAnimation { duration: F.dauer; easing.type: Easing.InOutQuad } } }
    background: Rectangle { radius: F.ecke + 3; color: F.karte; border.color: F.linie; Schatten { ecke: F.ecke + 3; lagen: 10; tief: 8; staerke: 2 } }
    contentItem: Column {
        id: inn
        spacing: 12
        Row {
            width: parent.width; spacing: 12
            Rectangle { id: kr; visible: !!p.f.zeichen; width: 42; height: 42; radius: 21; color: Qt.alpha(p.f.rot ? "#e5484d" : F.akzent, .16); Z { anchors.centerIn: parent; width: 22; height: 22; zeichen: p.f.zeichen || ""; farbe: p.f.rot ? (F.dunkel ? "#ff8a8a" : "#c42b1c") : F.akzentwort } }
            Column {
                width: parent.width - (kr.visible ? 56 : 0); spacing: 6
                T { width: parent.width; text: p.f.titel || ""; font.pixelSize: 16; font.weight: Font.DemiBold; wrapMode: Text.WrapAtWordBoundaryOrAnywhere; maximumLineCount: 3 }
                T { visible: !!p.f.text; width: parent.width; text: p.f.text || ""; color: F.neben; wrapMode: Text.Wrap }
            }
        }
        Feld { id: feld; visible: !!p.f.feld; width: parent.width; placeholderText: p.f.feld || ""; onAccepted: p.bestaetige(); onTextEdited: p.fehler = "" }
        Loader { id: lader; visible: active; active: ["eigenschaften", "programme", "tasten", "anmeldung"].includes(p.art); width: parent.width; sourceComponent: p.art === "eigenschaften" ? eig : p.art === "programme" ? prog : p.art === "tasten" ? tast : p.art === "anmeldung" ? anm : null }
        T { visible: p.fehler !== ""; width: parent.width; text: p.fehler; color: F.dunkel ? "#ff8a8a" : "#c42b1c"; wrapMode: Text.Wrap }
        Row {
            anchors.right: parent.right; spacing: 8
            Knopf { visible: p.art !== "eigenschaften" && p.art !== "tasten"; text: "Abbrechen"; onClicked: p.close() }
            Knopf { id: ja; visible: !!p.f.ja; text: p.f.ja || ""; betont: true; rot: !!p.f.rot; enabled: !p.f.feld || !!p.f.leer || feld.text.trim() !== ""; onClicked: p.bestaetige() }
        }
    }
    Component {
        id: eig
        Row {
            id: beide
            spacing: 30
            Column {
            width: D.werte.bastler ? (beide.width - 30) * .46 : beide.width
            spacing: 12
            Auskunft { id: aus; uri: p.f.uri || ""; warten: 1 }
            Row {
                spacing: 16; width: parent.width
                Symbol { width: 84; height: 84; ordner: !!aus.d && aus.d.ordner; farbe: aus.d ? aus.d.farbe : ""; zeichen: aus.d ? aus.d.zeichen : ""; gruppe: aus.d ? aus.d.gruppe : "sonst"; endung: aus.d ? aus.d.endung : ""; vorschau: aus.d ? aus.d.vorschau : ""; inhalt: aus.d ? aus.d.inhalt : [] }
                T { anchors.verticalCenter: parent.verticalCenter; width: parent.width - 100; text: aus.d ? aus.d.name : ""; font.pixelSize: 16; font.weight: Font.DemiBold; wrapMode: Text.WrapAtWordBoundaryOrAnywhere; maximumLineCount: 3 }
            }
            Angaben { width: parent.width; d: aus.d; alles: true; links: 92 }
            Haken { visible: !!aus.d && !aus.d.ordner && (aus.d.startbar || ["programm", "code"].includes(aus.d.gruppe)); text: "Darf als Programm gestartet werden"; an: !!aus.d && aus.d.startbar; onGeklickt: { D.startbar(p.f.uri, !an); aus.neu(); } }
            Row {
                spacing: 8
                Knopf { text: "Pfad kopieren"; onClicked: D.kopiereText(aus.d.pfad) }
                Knopf { visible: !!aus.d && !aus.d.ordner; text: "Öffnen mit …"; onClicked: { const d = aus.d, u = p.f.uri; p.close(); Qt.callLater(() => p.programme([u], d.mime, d.name)); } }
            }
            }
            Rechte { visible: D.werte.bastler; width: (beide.width - 30) * .54; uri: p.f.uri || ""; d: aus.d; onGeaendert: aus.neu() }
        }
    }
    Component {
        id: prog
        Column {
            id: pr
            spacing: 12
            property bool immer: false
            readonly property var erstes: pf
            readonly property var alle: D.programmeFuer(p.f.mime || "", true)
            readonly property var passend: D.programmeFuer(p.f.mime || "", false)
            readonly property var gezeigt: { const w = pf.text.trim().toLowerCase(), da = passend.map(x => x.id); return w ? alle.filter(x => x.name.toLowerCase().includes(w)) : passend.concat(alle.filter(x => !da.includes(x.id))); }
            function nimm(x) { D.oeffneMit(p.f.uris, x.id, p.f.mime, immer); p.close(); }
            Feld { id: pf; width: parent.width; placeholderText: "Programm suchen"; onAccepted: if (pr.gezeigt.length) pr.nimm(pr.gezeigt[0]) }
            ListView {
                width: parent.width; height: Math.min(300, count * 42); clip: true; model: pr.gezeigt; boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: Rollbalken {}
                delegate: Rectangle {
                    required property var modelData
                    width: ListView.view.width - 10; height: 42; radius: F.klein; color: hm.containsMouse ? F.wahl : "transparent"
                    Image { x: 9; anchors.verticalCenter: parent.verticalCenter; width: 26; height: 26; source: D.symbol(modelData.bild); sourceSize: Qt.size(48, 48) }
                    T { x: 46; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 54; text: modelData.name }
                    MouseArea { id: hm; anchors.fill: parent; hoverEnabled: true; onClicked: pr.nimm(modelData) }
                }
            }
            Haken { text: "Solche Dateien immer damit öffnen"; an: pr.immer; onGeklickt: pr.immer = !pr.immer }
        }
    }
    Component {
        id: tast
        Grid {
            columns: 2; columnSpacing: 26; rowSpacing: 8
            Repeater {
                readonly property var b: p.befehle
                model: [["Eingabe", "Öffnen"], ["Leertaste", "Schnell ansehen"], ["Rücktaste", "Zurück"], ["F2", "Umbenennen"], ["Entf", "In den Papierkorb"], ["Strg+C, X, V", "Kopieren, Ausschneiden, Einfügen"], ["Strg+Z", "Rückgängig"], ["Strg+A", "Alles auswählen"], ["Alt+Eingabe", "Eigenschaften"]]
                    .concat(b.gueltig.filter(x => b.taste(x.id) && !["reiterwieder", "zurueck", "vor", "neuladen", "ganz", "hilfe", "groesser", "kleiner"].includes(x.id)).map(x => [b.taste(x.id), x.name]))
                Row {
                    required property var modelData
                    width: (p.width - 44 - 26) / 2; spacing: 10
                    Rectangle { id: tk; width: tt.implicitWidth + 16; height: 24; radius: 4; color: Qt.alpha(F.text, .08); border.color: F.linie; T { id: tt; anchors.centerIn: parent; text: modelData[0]; font.pixelSize: 12; font.weight: Font.DemiBold } }
                    T { anchors.verticalCenter: parent.verticalCenter; width: parent.width - tk.width - 10; text: modelData[1]; font.pixelSize: 13 }
                }
            }
        }
    }
    Component {
        id: anm
        Column {
            id: am
            readonly property var a: p.f.a || ({})
            readonly property var erstes: a.wahl ? null : a.mitName && !a.nochmal ? n1 : n3
            property bool gast: false
            property bool merken: D.werte.wortmerken
            spacing: 10
            function antwort() { const w = { name: n1.text, bereich: n2.text, wort: n3.text, gast: gast }; if (a.merkbar && !gast) w.merken = merken; return w; }
            Haken { visible: !!am.a.gast; text: "Als Gast, ohne Passwort"; an: am.gast; onGeklickt: am.gast = !am.gast }
            Feld { id: n1; visible: !!am.a.mitName && !am.gast; width: parent.width; placeholderText: "Name"; text: am.a.name || "" ; onAccepted: n3.forceActiveFocus() }
            Feld { id: n2; visible: !!am.a.mitBereich && !am.gast; width: parent.width; placeholderText: "Arbeitsgruppe"; text: am.a.bereich || "" }
            Feld { id: n3; visible: !am.a.wahl && !am.gast; width: parent.width; placeholderText: "Passwort"; echoMode: TextInput.Password; onAccepted: p.bestaetige() }
            Haken { visible: !!am.a.merkbar && !am.gast; text: "Passwort bis zum Abmelden merken"; an: am.merken; onGeklickt: am.merken = !am.merken }
            Repeater { model: am.a.wahl || []; Knopf { required property string modelData; required property int index; text: modelData; onClicked: { p.beantwortet = true; D.anmeldungFertig({ nummer: index }); p.close(); } } }
        }
    }
}
