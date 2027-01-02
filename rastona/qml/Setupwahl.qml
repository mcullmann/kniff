import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

// Setups (Win+U): Eine Karte öffnet alles, was dazugehört, an seinem Platz. Darunter lässt sich der jetzige Stand merken.
FocusScope {
    id: feld
    readonly property var liste: JSON.parse(Setups.liste)
    readonly property var gewaehlt: liste.find(s => s.id === mehr) || null
    readonly property var offen: { K.fensterzahl; return Setups.offen(); }
    readonly property int spalten: Math.min(3, Math.max(1, Math.floor((K.lage.frei.width - 60) / 220)))
    readonly property int breite: Math.min(K.lage.frei.width - 16, spalten * 212 + 24)
    readonly property int hoehe: spalte.implicitHeight + 32
    property int jetzt: 0
    property string mehr: ""        // die Karte, zu der gerade die Knöpfe zu sehen sind
    property bool umbenennen: false
    property bool nurHier: false
    property bool auchKlein: false
    readonly property int klein: nurHier ? offen.kleinhier : offen.klein
    readonly property int zahl: (nurHier ? offen.hier : offen.alle) + (auchKlein ? klein : 0)
    onMehrChanged: umbenennen = false

    function oeffne(i) { if (liste[i]) Setups.stelleHer(liste[i].id); }
    function merke(name) {
        if (name.trim() === "" || zahl === 0) return;
        const gleich = liste.find(s => s.name.toLowerCase() === name.trim().toLowerCase());
        if (gleich) { mehr = gleich.id; return; }       // dann ist „Stand von jetzt übernehmen“ gemeint
        Setups.merke(name.trim(), nurHier, auchKlein);
        eingabe.text = "";
        K.klappe_zu();
    }
    Component.onCompleted: if (liste.length === 0) eingabe.forceActiveFocus(); else gitter.forceActiveFocus()

    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 16 }
        spacing: 12
        RowLayout {
            Ueberschrift { Layout.fillWidth: true; text: "Setups" }
            Knopf { visible: Setups.gibtZurueck; bild: "widerruf"; text: "Zurück"; Accessible.name: "Zurück zum Stand vor dem letzten Setup"; onClicked: { K.klappe_zu(); Setups.zurueck(); } }
            Bildknopf { bild: "zahnrad"; text: "Setups einrichten"; onClicked: K.tue("einstellungen-setups") }
        }
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            color: Thema.neben
            text: feld.liste.length ? "Ein Klick öffnet alles, was dazugehört, und legt es an seinen Platz. Mit der Tastatur: die Ziffer drücken."
                                    : "Ein Setup merkt sich, welche Programme offen sind und wo sie liegen. Öffne, was du brauchst, und leg es hin, wie es dir gefällt. Dann gib dem Ganzen unten einen Namen. Später genügt ein Klick, und alles liegt wieder so da."
        }
        Rollfeld {
            id: rolle
            visible: feld.liste.length > 0
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(gitter.height, 2 * 178 + 40)
            contentWidth: availableWidth
            Grid {
                id: gitter
                width: rolle.width
                columns: feld.spalten
                spacing: 8
                focus: true
                Keys.onRightPressed: feld.jetzt = Math.min(feld.liste.length - 1, feld.jetzt + 1)
                Keys.onLeftPressed: feld.jetzt = Math.max(0, feld.jetzt - 1)
                Keys.onDownPressed: feld.jetzt = Math.min(feld.liste.length - 1, feld.jetzt + feld.spalten)
                Keys.onUpPressed: feld.jetzt = Math.max(0, feld.jetzt - feld.spalten)
                Keys.onReturnPressed: feld.oeffne(feld.jetzt)
                Keys.onEnterPressed: feld.oeffne(feld.jetzt)
                Keys.onPressed: e => {
                    const n = Worte.ziffer(e) - 1;
                    if (n >= 0 && n < 9 && feld.liste[n]) { feld.oeffne(n); e.accepted = true; }
                }
                Repeater {
                    model: feld.liste
                    Rectangle {
                        id: karte
                        required property var modelData
                        required property int index
                        readonly property bool an: gitter.activeFocus && feld.jetzt === index
                        width: (gitter.width - (feld.spalten - 1) * 8) / feld.spalten
                        height: 170
                        radius: Thema.ecke
                        color: maus.containsMouse || an ? Qt.alpha(Thema.akzent, .24) : Qt.alpha(Thema.text, .06)
                        border.width: an || feld.mehr === modelData.id ? 2 : 0
                        border.color: Thema.akzent
                        Accessible.role: Accessible.Button
                        Accessible.name: "Setup " + modelData.name + " öffnen, " + modelData.text
                        Accessible.onPressAction: feld.oeffne(index)
                        MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onEntered: feld.jetzt = karte.index; onClicked: feld.oeffne(karte.index) }
                        SetupBild { id: klein; x: 10; y: 10; width: parent.width - 20; height: 98; setup: karte.modelData }
                        Rectangle {
                            visible: karte.index < 9
                            anchors { left: klein.left; top: klein.top; margins: 6 }
                            width: 22; height: 22; radius: 11
                            color: Thema.akzent
                            Schrift { anchors.centerIn: parent; text: karte.index + 1; color: Thema.akzenttext; font.pixelSize: 13; font.weight: Font.DemiBold }
                        }
                        Schrift { id: name; x: 12; y: 114; width: parent.width - 58; text: karte.modelData.name; textFormat: Text.PlainText; elide: Text.ElideRight; font.weight: Font.DemiBold }
                        Schrift { x: 12; y: 137; width: parent.width - 58; text: karte.modelData.jetzt ? "Gerade offen" : karte.modelData.text; elide: Text.ElideRight; color: Thema.neben; font.pixelSize: 13 }
                        Bildknopf {
                            anchors { right: parent.right; bottom: parent.bottom; margins: 8 }
                            bild: "stift"; groesse: 16
                            text: "„" + karte.modelData.name + "“ ändern"
                            onClicked: feld.mehr = feld.mehr === karte.modelData.id ? "" : karte.modelData.id
                        }
                    }
                }
            }
        }
        Flow {
            visible: feld.gewaehlt !== null && !feld.umbenennen
            Layout.fillWidth: true
            spacing: 8
            Knopf { bild: "haken"; betont: true; enabled: feld.offen.alle > 0; text: "Stand von jetzt übernehmen"; onClicked: { const s = feld.mehr; K.klappe_zu(); Setups.uebernimm(s); } }
            Knopf { visible: feld.gewaehlt !== null && feld.gewaehlt.vorher; bild: "widerruf"; text: "Vorigen Stand zurückholen"; onClicked: Setups.alterStand(feld.mehr) }
            Knopf { bild: "nadel"; text: feld.gewaehlt && feld.gewaehlt.fest ? "Aus der Leiste nehmen" : "In die Leiste"; onClicked: Setups.hefteAn(feld.mehr, !feld.gewaehlt.fest) }
            Knopf { bild: "stift"; text: "Umbenennen"; onClicked: { feld.umbenennen = true; neuerName.text = feld.gewaehlt.name; neuerName.forceActiveFocus(); neuerName.selectAll(); } }
            Knopf {
                property bool fragt: false
                bild: "muell"
                betont: fragt
                text: fragt ? "Wirklich löschen?" : "Löschen"
                onClicked: { if (fragt) { const s = feld.mehr; feld.mehr = ""; Setups.entferne(s); } fragt = !fragt; }
                onVisibleChanged: fragt = false
            }
        }
        RowLayout {
            visible: feld.umbenennen && feld.gewaehlt !== null
            spacing: 8
            Eingabe { id: neuerName; Layout.fillWidth: true; maximumLength: 40; Accessible.name: "Neuer Name"; onAccepted: ok.clicked() }
            Knopf { id: ok; betont: true; text: "Fertig"; enabled: neuerName.text.trim() !== ""; onClicked: { Setups.benenne(feld.mehr, neuerName.text); feld.umbenennen = false; } }
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Qt.alpha(Thema.text, .15) }
        Schrift { text: "So merken, wie es jetzt ist"; font.weight: Font.DemiBold }
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            color: Thema.neben
            readonly property int n: feld.zahl
            text: n === 0 ? "Gerade ist nichts offen. Öffne zuerst die Programme, die dazugehören sollen."
                  : (n === 1 ? "Ein Fenster kommt" : n + " Fenster kommen") + " hinein" + (feld.nurHier ? ", nur die von dieser Arbeitsfläche." : feld.offen.flaechen > 1 ? ", von " + feld.offen.flaechen + " Arbeitsflächen." : ".")
        }
        RowLayout {
            enabled: feld.zahl > 0
            opacity: enabled ? 1 : .5
            spacing: 8
            Eingabe { id: eingabe; Layout.fillWidth: true; maximumLength: 40; placeholderText: "Name, zum Beispiel Arbeit"; onAccepted: feld.merke(text) }
            Knopf { bild: "plus"; betont: true; text: "Merken"; enabled: eingabe.text.trim() !== ""; onClicked: feld.merke(eingabe.text) }
        }
        Flow {
            visible: feld.zahl > 0
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: Setups.vorschlaege
                Knopf { required property var modelData; text: modelData; Accessible.name: "Als „" + modelData + "“ merken"; onClicked: feld.merke(modelData) }
            }
        }
        Umschalter { visible: feld.offen.flaechen > 1 || feld.nurHier; text: "Nur diese Arbeitsfläche"; checked: feld.nurHier; onToggled: feld.nurHier = checked }
        Umschalter { visible: feld.offen.klein > 0; text: feld.offen.klein === 1 ? "Auch das Fenster, das in der Leiste liegt" : "Auch die " + feld.offen.klein + " Fenster, die in der Leiste liegen"; checked: feld.auchKlein; onToggled: feld.auchKlein = checked }
    }
}
