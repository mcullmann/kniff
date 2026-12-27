import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."

// Texte, die immer auf derselben Ziffer der Zwischenablage liegen.
Column {
    id: seite
    spacing: 10
    readonly property string roh: K.festtexte       // eigener Schritt: Sonst baute jedes Kopieren die Liste neu auf und die offene Maske verlöre ihren Text
    readonly property var liste: JSON.parse(roh)
    readonly property var freie: [1, 2, 3, 4, 5, 6, 7, 8, 9].filter(p => !liste.some(e => e.platz === p))
    property int offen: -1              // Platz, der gerade bearbeitet wird; 0: ein neuer Text

    // Nicht in der Maske selbst: Nach dem Speichern baut sich die Liste neu auf, und die Maske gibt es dann nicht mehr.
    function speichere(vorher, platz, name, text) {
        const f = K.setzeFest(vorher, platz, name, text);
        if (f === "") offen = -1;
        return f;
    }

    component Maske: Column {
        id: maske
        property var e: ({ platz: 0, name: "", text: "" })
        property int platz: e.platz || seite.freie[0] || 0
        property string fehler: ""
        width: parent ? parent.width : 0
        padding: 16
        spacing: 10
        Component.onCompleted: { name.text = e.name; text.text = e.text; (e.platz ? text : name).forceActiveFocus(); }
        Eingabe { id: name; width: parent.width - 32; maximumLength: 40; placeholderText: "Name, zum Beispiel: Meine Adresse"; Accessible.name: "Name des festen Textes" }
        Rectangle {
            width: parent.width - 32
            height: 120
            radius: Thema.ecke
            color: Thema.feld
            border.width: text.activeFocus ? 2 : 1
            border.color: text.activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .3)
            ScrollView {
                anchors { fill: parent; margins: 3 }
                TextArea {
                    id: text
                    Accessible.name: "Text"
                    wrapMode: TextEdit.Wrap
                    textFormat: TextEdit.PlainText
                    background: null
                    color: Thema.text
                    placeholderText: "Dieser Text wird eingefügt."
                    placeholderTextColor: Thema.neben
                    selectionColor: Thema.akzent
                    selectedTextColor: Thema.akzenttext
                    font.family: Thema.schriftart
                    font.pixelSize: 15
                    KeyNavigation.priority: KeyNavigation.BeforeItem
                    KeyNavigation.tab: fertig
                }
            }
        }
        Schrift { visible: maske.fehler !== ""; width: parent.width - 32; wrapMode: Text.WordWrap; color: "#e5534b"; text: maske.fehler }
        RowLayout {
            width: parent.width - 32
            spacing: 10
            Schrift { text: "Ziffer" }
            Waehler {
                Layout.preferredWidth: 80
                name: "Ziffer"
                werte: seite.freie.concat(maske.e.platz ? [maske.e.platz] : []).sort().map(p => [p, String(p)])
                wert: maske.platz
                onGewaehlt: neu => maske.platz = neu
            }
            Item { Layout.fillWidth: true }
            Knopf { text: "Abbrechen"; onClicked: seite.offen = -1 }
            Knopf {
                id: fertig
                text: "Speichern"; bild: "haken"; betont: true
                enabled: text.text.trim() !== ""
                onClicked: { const f = seite.speichere(maske.e.platz, maske.platz, name.text, text.text); if (f) maske.fehler = f; }
            }
        }
    }

    Karte {
        width: parent.width
        titel: "Feste Texte"
        Schrift {
            width: parent.width
            padding: 16
            wrapMode: Text.WordWrap
            color: Thema.neben
            text: "Was du oft brauchst, liegt hier immer auf derselben Ziffer: zum Beispiel deine Adresse. Einfügen: Win + V, dann die Ziffer. Noch schneller: Win + Alt + Ziffer.\nBitte keine Passwörter: Die Texte liegen unverschlüsselt auf diesem Rechner."
        }
        Repeater {
            model: seite.liste
            Column {
                id: eintrag
                required property var modelData
                readonly property bool auf: seite.offen === modelData.platz
                width: parent.width
                Rectangle { width: parent.width; height: 1; color: Qt.alpha(Thema.text, .08) }
                RowLayout {
                    x: 16
                    width: parent.width - 26
                    height: 56
                    spacing: 12
                    Taste { text: eintrag.modelData.platz; schrift: Thema.text }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Schrift { visible: text !== ""; Layout.fillWidth: true; text: eintrag.modelData.name; textFormat: Text.PlainText; font.weight: Font.DemiBold; elide: Text.ElideRight }
                        Schrift { Layout.fillWidth: true; text: eintrag.modelData.text.slice(0, 200).trim().replace(/\s+/g, " "); textFormat: Text.PlainText; color: Thema.neben; elide: Text.ElideRight }
                    }
                    Schrift { visible: weg.sicher; text: "Wirklich löschen?" }
                    Knopf { visible: weg.sicher; text: "Nein"; onClicked: weg.sicher = false }
                    Knopf { visible: weg.sicher; text: "Löschen"; betont: true; onClicked: { seite.offen = -1; K.loescheFest(eintrag.modelData.platz); } }
                    Bildknopf { visible: !weg.sicher; bild: eintrag.auf ? "hoch" : "stift"; groesse: 16; text: eintrag.auf ? "Zuklappen" : "Bearbeiten"; onClicked: seite.offen = eintrag.auf ? -1 : eintrag.modelData.platz }
                    Bildknopf { id: weg; property bool sicher: false; visible: !sicher; bild: "muell"; groesse: 16; text: "Löschen"; onClicked: sicher = true }
                }
                Loader { width: parent.width; active: eintrag.auf; visible: active; sourceComponent: Maske { e: eintrag.modelData } }
            }
        }
        Loader { width: parent.width; active: seite.offen === 0; visible: active; sourceComponent: Maske {} }
    }
    Knopf { visible: seite.offen !== 0 && seite.freie.length > 0; bild: "plus"; text: "Neuer fester Text"; onClicked: seite.offen = 0 }
    Schrift { visible: seite.freie.length === 0; color: Thema.neben; text: "Alle neun Ziffern sind belegt." }
}
