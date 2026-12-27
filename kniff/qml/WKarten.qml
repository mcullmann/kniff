import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

// Karteikarten nach dem Verfahren von Leitner: Was man kann, kommt immer seltener, was nicht, gleich wieder.
ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Karteikarten"
    readonly property var liste: karte.o.liste
    readonly property var abstaende: { const z = karte.o.abstaende.split(",").map(Number).filter(n => n > 0 && n < 3650); return z.length ? z : [1, 3, 7, 21]; }
    readonly property var dran: liste.map((k, i) => i).filter(i => liste[i].dran <= karte.zeit.heute)
    property int zuletzt: -1            // nicht zweimal hintereinander dieselbe
    readonly property int nr: { const rest = dran.filter(i => i !== zuletzt); return rest.length ? rest[(zuletzt + 1) % rest.length] : dran.length ? dran[0] : -1; }
    readonly property var k: nr >= 0 ? liste[nr] : null
    property bool offen: false
    property string gemeldet: ""
    function antworte(gewusst) {
        const i = nr, fach = gewusst ? Math.min(k.fach + 1, abstaende.length + 1) : 1, d = Worte.ausSchluessel(karte.zeit.heute);
        if (gewusst) d.setDate(d.getDate() + abstaende[Math.min(fach - 2, abstaende.length - 1)]);
        offen = false;
        zuletzt = i;
        karte.setze("liste", liste.map((a, j) => j === i ? Object.assign({}, a, { fach: fach, dran: Worte.schluessel(d) }) : a));
    }
    // Je Zeile eine Karte, die Seiten getrennt durch Tabulator, Strichpunkt oder Gleichheitszeichen
    function ausText(t) {
        const neu = t.split("\n").map(z => /^\s*(.+?)\s*(?:\t|;|=| – | - )\s*(.+?)\s*$/.exec(z)).filter(m => m).map(m => ({ vorn: m[1], hinten: m[2], fach: 1, dran: "" }))
            .filter(n => !liste.some(a => a.vorn === n.vorn && a.hinten === n.hinten));
        if (neu.length) karte.setze("liste", liste.concat(neu));
        gemeldet = neu.length ? neu.length + (neu.length === 1 ? " Karte" : " Karten") + " dazu." : "Darin war nichts Neues. Je Zeile eine Karte, zum Beispiel: Haus = house";
    }
    spacing: 8
    Rectangle {
        visible: !feld.karte.einstellen && feld.k !== null
        Layout.fillWidth: true
        implicitHeight: Math.max(96, inhalt.implicitHeight + 28)
        radius: Math.min(Thema.ecke, 10)
        color: Qt.alpha(Thema.text, zeiger.containsMouse && !feld.offen ? .12 : .07)
        border.width: activeFocus ? 2 : 1; border.color: activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .15)
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: "Karte umdrehen"
        Accessible.onPressAction: feld.offen = true
        Keys.onSpacePressed: feld.offen = true
        Keys.onRightPressed: if (feld.offen) feld.antworte(true)
        Keys.onLeftPressed: if (feld.offen) feld.antworte(false)
        ColumnLayout {
            id: inhalt
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 14 }
            spacing: 8
            Schrift { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; font.pixelSize: 20; font.weight: Font.DemiBold; text: feld.k ? (feld.karte.o.umgekehrt ? feld.k.hinten : feld.k.vorn) : "" }
            Schrift { visible: feld.offen; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; font.pixelSize: 18; text: feld.k ? (feld.karte.o.umgekehrt ? feld.k.vorn : feld.k.hinten) : "" }
        }
        MouseArea { id: zeiger; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: feld.offen = true }
    }
    RowLayout {
        visible: !feld.karte.einstellen && feld.k !== null
        spacing: 6
        Knopf { visible: !feld.offen; Layout.fillWidth: true; mittig: true; text: "Umdrehen"; onClicked: feld.offen = true }
        Knopf { visible: feld.offen; Layout.fillWidth: true; mittig: true; Layout.preferredWidth: 1; bild: "widerruf"; text: "Noch nicht"; onClicked: feld.antworte(false) }
        Knopf { visible: feld.offen; Layout.fillWidth: true; mittig: true; Layout.preferredWidth: 1; betont: true; bild: "haken"; text: "Gewusst"; onClicked: feld.antworte(true) }
    }
    Schrift { visible: !feld.karte.einstellen && feld.liste.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: feld.k ? 12 : 14; color: Thema.neben; text: feld.k ? "Heute noch " + feld.dran.length : "Für heute geschafft! Morgen geht es weiter." }
    Schrift { visible: !feld.karte.einstellen && feld.liste.length === 0; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Schreibe Vokabeln oder Fragen auf Karten. Was du kannst, kommt seltener wieder." }
    Knopf { visible: !feld.karte.einstellen && feld.liste.length === 0; betont: true; bild: "plus"; text: "Karten anlegen"; onClicked: feld.karte.einstellen = true }
    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 6
        Eingabe { id: vorn; Layout.fillWidth: true; placeholderText: "Vorne, zum Beispiel: Haus"; onAccepted: hinten.forceActiveFocus() }
        Eingabe { id: hinten; Layout.fillWidth: true; placeholderText: "Hinten, zum Beispiel: house"; onAccepted: dazu.clicked() }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Knopf { id: dazu; betont: true; padding: 5; bild: "plus"; text: "Karte dazu"; enabled: vorn.text.trim() !== "" && hinten.text.trim() !== ""; onClicked: if (enabled) { feld.karte.setze("liste", feld.liste.concat([{ vorn: vorn.text.trim(), hinten: hinten.text.trim(), fach: 1, dran: "" }])); vorn.text = hinten.text = ""; vorn.forceActiveFocus(); } }
            Knopf { padding: 5; bild: "ablage"; text: "Kopierte Liste einfügen"; onClicked: feld.ausText(Widgets.ausAblage()) }
        }
        Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: feld.gemeldet }
        Eingabe { id: suche; visible: feld.liste.length > 8; Layout.fillWidth: true; placeholderText: feld.liste.length + " Karten durchsuchen" }
        Repeater {
            model: feld.karte.einstellen ? feld.liste.map((a, i) => ({ vorn: a.vorn, hinten: a.hinten, nr: i })).filter(a => (a.vorn + " " + a.hinten).toLowerCase().includes(suche.text.toLowerCase())).slice(-8).reverse() : []
            RowLayout {
                required property var modelData
                Schrift { Layout.fillWidth: true; text: modelData.vorn + " = " + modelData.hinten; elide: Text.ElideRight; font.pixelSize: 13 }
                Sicher { text: "Entfernen"; onJa: feld.karte.setze("liste", feld.liste.filter((a, i) => i !== modelData.nr)) }
            }
        }
    }
}
