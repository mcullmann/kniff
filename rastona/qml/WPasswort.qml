import QtQuick
import QtQuick.Layouts

// Passwörter aus KeePassXC: aufschließen, suchen, kopieren. Hier kommen nur Namen an; kopiert wird in Python (passwort.py), nie über QML.
ColumnLayout {
    id: feld
    required property var karte
    readonly property var p: Widgets.passwoerter
    property int nr: 0
    readonly property var s: { nr; Widgets.richtetEin; karte.o.datei; karte.o.schluessel; karte.o.stick; return JSON.parse(p.stand(karte.kennung)); }
    readonly property bool offen: s.stand === "offen"
    readonly property string titel: offen ? s.name : "Passwörter"
    property string gewaehlt: ""
    property var liste: []              // bleibt dieselbe, solange sich die Treffer nicht ändern: Sonst entstünden bei jedem Klick alle Zeilen neu
    readonly property string treffer: JSON.stringify(s.liste || [])
    onTrefferChanged: liste = JSON.parse(treffer)
    readonly property string aktiv: liste.some(e => e.nr === gewaehlt) ? gewaehlt : suche.text !== "" && liste.length ? liste[0].nr : ""
    property real jetzt: Date.now()
    readonly property int rest: s.kopiert && s.kopiert.bis ? Math.max(0, Math.ceil((s.kopiert.bis - jetzt) / 1000)) : 0
    Connections { target: feld.p; function onGeaendert(k) { if (!k || k === feld.karte.kennung) { feld.jetzt = Date.now(); feld.nr++; } } }
    Timer { running: feld.rest > 0; repeat: true; interval: 500; onTriggered: feld.jetzt = Date.now() }
    onOffenChanged: { gewaehlt = ""; suche.text = ""; if (offen) Qt.callLater(suche.forceActiveFocus); }
    function auf() { const w = geheim.text; geheim.text = ""; p.schliesse_auf(karte.kennung, w); }
    spacing: 8

    component Satz: Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben }

    // ---- KeePassXC fehlt
    Satz { visible: !feld.s.da; text: "KeePassXC ist ein Tresor für deine Passwörter. Du merkst dir nur noch ein einziges. Das Programm ist kostenlos und fehlt hier noch." }
    Knopf { visible: !feld.s.da; betont: true; enabled: !Widgets.richtetEin; text: Widgets.richtetEin ? "Wird eingerichtet …" : "KeePassXC einrichten"; onClicked: Widgets.richteEin("keepassxc") }

    // ---- Welche Datei?
    ColumnLayout {
        id: wahl
        visible: feld.s.da && !feld.offen && (!feld.s.gibts || feld.karte.einstellen)
        readonly property var funde: visible ? JSON.parse(feld.p.funde()) : []
        spacing: 6
        Satz { visible: feld.s.datei !== "" && !feld.s.gibts; text: "Die Passwortdatei „" + feld.s.name + "“ ist nicht mehr da, wo sie war." }
        Satz { visible: !feld.s.gibts || wahl.funde.length > 1; text: wahl.funde.length ? "Welche Datei gehört dir?" : "Hast du schon eine Passwortdatei? Sie endet auf .kdbx. Sonst legst du in KeePassXC eine neue an." }
        Repeater {
            model: wahl.funde
            Knopf { required property var modelData; Layout.fillWidth: true; padding: 6; bild: feld.s.datei === modelData.pfad ? "haken" : "schloss"; text: modelData.name + "  (" + modelData.ordner + ")"; onClicked: feld.p.nimm(feld.karte.kennung, "datei", modelData.pfad) }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Knopf { padding: 6; bild: "ordner"; text: "Datei suchen"; onClicked: feld.p.waehle(feld.karte.kennung, "datei") }
            Knopf { visible: !feld.s.gibts; padding: 6; bild: "plus"; text: "Neue anlegen"; onClicked: feld.p.programm(feld.karte.kennung) }
            Knopf { visible: feld.karte.einstellen; padding: 6; bild: "schloss"; text: feld.s.schluessel || "Schlüsseldatei"; onClicked: feld.p.waehle(feld.karte.kennung, "schluessel") }
            Bildknopf { visible: feld.karte.einstellen && feld.s.eigener; bild: "zu"; groesse: 12; padding: 8; text: "Ohne Schlüsseldatei"; onClicked: feld.p.nimm(feld.karte.kennung, "schluessel", "") }
        }
    }

    // ---- Zu: das eine Passwort
    ColumnLayout {
        visible: feld.s.da && feld.s.gibts && !feld.offen && !feld.karte.einstellen
        spacing: 8
        Satz { visible: feld.s.ki; text: "Gerade bedient eine KI deinen Rechner. Solange bleibt der Tresor zu, damit sie nichts mitliest." }
        Satz { visible: !feld.s.ki; text: "Tippe das Passwort für „" + feld.s.name + "“ ein." + (feld.s.falsch ? " Die Datei liegt im Ordner „" + feld.s.ordner + "“." : "") }
        Satz { visible: feld.s.schluessel !== "" && !feld.s.ki; font.pixelSize: 13; text: "Dazu nehme ich deine Schlüsseldatei „" + feld.s.schluessel + "“." }
        RowLayout {
            visible: !feld.s.ki
            spacing: 6
            Eingabe {
                id: geheim
                Layout.fillWidth: true
                enabled: feld.s.stand === "zu"
                echoMode: TextInput.Password
                inputMethodHints: Qt.ImhSensitiveData | Qt.ImhHiddenText | Qt.ImhNoPredictiveText
                placeholderText: feld.s.stand === "zu" ? "Dein Tresor-Passwort" : "Schließe auf …"
                Accessible.name: "Dein Tresor-Passwort"
                onAccepted: feld.auf()
                onVisibleChanged: if (!visible) text = ""
            }
            Knopf { visible: feld.s.stand === "zu"; betont: true; padding: 8; text: "Öffnen"; onClicked: feld.auf() }
            Knopf { visible: feld.s.stand !== "zu"; padding: 8; text: "Abbrechen"; onClicked: feld.p.sperre(feld.karte.kennung) }
        }
        Satz { visible: feld.s.stick !== "" && feld.s.stand !== "zu"; text: "Berühre jetzt deinen Sicherheitsstick." }
    }

    Schrift { visible: text !== "" && !feld.offen && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; font.weight: Font.DemiBold; text: feld.s.fehler; Accessible.role: Accessible.AlertMessage }
    // Das Passwort stimmt oft, und trotzdem fehlt etwas: KeePassXC setzt Schlüsseldatei und Stick von selbst ein.
    Satz { visible: feld.s.falsch && !feld.offen && !feld.karte.einstellen; text: "Stimmt das Passwort sicher? Dann braucht deine Datei vielleicht noch eine Schlüsseldatei oder einen Sicherheitsstick, oder es ist die falsche Datei." }
    Flow {
        visible: feld.s.falsch && !feld.offen && !feld.karte.einstellen
        Layout.fillWidth: true
        spacing: 6
        Knopf { padding: 6; bild: "schloss"; text: "Schlüsseldatei wählen"; onClicked: feld.p.waehle(feld.karte.kennung, "schluessel") }
        Knopf { visible: feld.s.stick === ""; padding: 6; bild: "chip"; text: "Ich habe einen Stick"; onClicked: { feld.karte.setze("stick", "2"); feld.karte.einstellen = false; } }
        Knopf { visible: feld.karte.o.stick !== ""; padding: 6; bild: "widerruf"; text: "Doch ohne Stick"; onClicked: feld.karte.setze("stick", "") }
        Knopf { padding: 6; bild: "ordner"; text: "Andere Datei"; onClicked: feld.karte.einstellen = true }
    }

    // ---- Offen
    RowLayout {
        visible: feld.offen && !feld.karte.einstellen
        spacing: 6
        Eingabe {
            id: suche
            Layout.fillWidth: true
            placeholderText: "Suchen: Bank, Schule, Spiel …"
            onTextChanged: { feld.gewaehlt = ""; if (feld.offen) feld.p.suche(feld.karte.kennung, text); }
            onAccepted: if (feld.aktiv) feld.p.gib(feld.karte.kennung, feld.aktiv, "passwort")
        }
        Knopf { padding: 8; bild: "schloss"; text: "Zu"; Accessible.name: "Abschließen"; onClicked: feld.p.sperre(feld.karte.kennung) }
    }
    Repeater {
        model: feld.offen && !feld.karte.einstellen ? feld.liste : []
        Rectangle {
            id: reihe
            required property var modelData
            readonly property string nr: modelData.nr
            readonly property bool dran: feld.aktiv === nr
            function waehle() { feld.gewaehlt = dran ? "-" : nr; }
            Layout.fillWidth: true
            implicitHeight: innen.implicitHeight + 12
            radius: Math.min(Thema.ecke, 8)
            color: Qt.alpha(Thema.text, maus.hovered || dran ? .11 : .05)
            border.width: activeFocus ? 2 : 0
            border.color: Thema.akzent
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: modelData.titel + ", " + modelData.nutzer
            Accessible.onPressAction: waehle()
            Keys.onReturnPressed: waehle()
            Keys.onSpacePressed: waehle()
            HoverHandler { id: maus; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: reihe.waehle() }
            ColumnLayout {
                id: innen
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 10; rightMargin: 8 }
                spacing: 4
                Schrift { Layout.fillWidth: true; text: reihe.modelData.titel || "Ohne Namen"; textFormat: Text.PlainText; elide: Text.ElideRight; font.pixelSize: 14; font.weight: Font.DemiBold }
                Schrift {
                    visible: text !== ""
                    Layout.fillWidth: true
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    font.pixelSize: 13
                    color: Thema.neben
                    text: [feld.karte.o.nutzer ? reihe.modelData.nutzer : "", feld.karte.o.gruppen ? reihe.modelData.gruppe : ""].filter(t => t).join("  ·  ")
                }
                Flow {
                    visible: reihe.dran
                    Layout.fillWidth: true
                    Layout.topMargin: 4
                    spacing: 6
                    component Kopie: Knopf {
                        required property string was
                        readonly property bool fertig: feld.rest > 0 && feld.s.kopiert.nr === reihe.nr && feld.s.kopiert.feld === was
                        padding: 6
                        onClicked: feld.p.gib(feld.karte.kennung, reihe.nr, was)
                    }
                    Kopie { was: "nutzer"; visible: reihe.modelData.nutzer !== ""; bild: fertig ? "haken" : "person"; text: "Name" }
                    Kopie { was: "passwort"; visible: reihe.modelData.passwort; betont: true; bild: fertig ? "haken" : "schloss"; text: "Passwort" }
                    Kopie { was: "code"; visible: reihe.modelData.code; bild: fertig ? "haken" : "uhr"; text: "Code" }
                    Kopie { was: "seite"; visible: reihe.modelData.seite; bild: "welt"; text: "Seite öffnen" }
                }
            }
        }
    }
    Satz { visible: feld.offen && !feld.karte.einstellen && feld.s.zahl === 0; text: feld.s.alle ? "Dazu finde ich nichts." : "Hier ist noch kein Passwort gespeichert. Öffne KeePassXC und lege eins an." }
    Satz { visible: feld.offen && !feld.karte.einstellen && feld.s.zahl > feld.liste.length; text: "Und " + (feld.s.zahl - feld.liste.length) + " weitere. Tippe ein Wort zum Suchen." }
    Satz {
        visible: feld.rest > 0 && !feld.karte.einstellen
        color: Thema.text
        text: "Kopiert. Klicke in das Feld, in das es soll, und drücke Strg + V. In " + feld.rest + " s ist es wieder weg." + (feld.s.kopiert.feld === "code" && feld.s.kopiert.rest < 8 ? " Beeil dich: Der Code wechselt gleich." : "")
    }
    Schrift { visible: text !== "" && feld.offen && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; font.weight: Font.DemiBold; text: feld.s.fehler; Accessible.role: Accessible.AlertMessage }
    Knopf { visible: feld.s.da && feld.s.gibts && !feld.karte.einstellen; padding: 6; bild: "fenster"; text: "KeePassXC öffnen"; onClicked: feld.p.programm(feld.karte.kennung) }
}
