import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."

// Links Suche und Bereiche, rechts der gewählte Bereich. Wer lostippt, sucht.
FocusScope {
    id: rahmen
    // Experten sehen alles. Für alle anderen bleibt es übersichtlich; „Erweitert“ zeigt den Rest einer Seite.
    readonly property bool bastler: R.werte["rastona.erweitert"]
    property bool mehr: false           // „Erweitert“ auf dieser Seite aufgeklappt
    readonly property bool alles: bastler || mehr || !!jetzt.fein
    readonly property var katalog: JSON.parse(R.seiten)
    readonly property var skinoptionen: [].concat(...JSON.parse(K.optionen).map(g => g.optionen))
    readonly property var seiten: bastler ? katalog : katalog.filter(s => !s.fein || s.id === seite)
    readonly property bool hatMehr: !jetzt.fein && jetzt.teile.some(t => !!t.mehr || teilFein(t) || (t.optionen || []).some(o => tief(o) && gilt(o.wenn)))
    // Erweitert ist auch, was dieser Rechner nicht hat: Ohne Akku braucht niemand die Einstellungen für den Akkubetrieb.
    function tief(o) { return !!o.fein || !!o.nur && !R.geraete[o.nur]; }
    function teilFein(t) { return !!t.fein || !!t.optionen && t.optionen.every(tief); }
    property string seite: "start"
    property string gesucht: ""         // Einstellung, die aus der Suche kommt und kurz aufleuchtet
    readonly property var jetzt: seiten.find(s => s.id === seite) || seiten[0]
    readonly property bool schmal: width < 760
    readonly property bool nurbilder: schmal && !eingabe.visible     // die Spalte zeigt nur Symbole
    readonly property var treffer: eingabe.text.trim() ? R.suche(eingabe.text) : []

    function gehe(ziel, option) {
        const s = katalog.find(s => s.id === ziel);
        if (s) {
            seite = ziel;
            // Führt die Suche zu etwas Erweitertem, klappt es gleich auf.
            if (option && s.teile.some(t => (t.optionen || []).some(o => (o.wie || o.id) === option && (tief(o) || t.fein)) || (t.skinoptionen || []).includes(option.slice(5)) && t.fein)) mehr = true;
        }
        gesucht = "";       // damit dieselbe Zeile auch beim zweiten Mal aufleuchtet
        gesucht = option || "";
        eingabe.text = "";
        if (!option) blatt.contentItem.contentY = 0;
        lies();
    }
    function schritt(n) {
        const s = seiten[seiten.findIndex(s => s.id === seite) + n];
        if (s) gehe(s.id, "");
    }
    function lies() {
        Auskunft.zeige(jetzt.teile.filter(t => t.liste && (alles || !teilFein(t))).map(t => t.liste));
    }
    onSeiteChanged: { mehr = false; blatt.contentItem.contentY = 0; lies(); }
    onAllesChanged: lies()

    // Eine Zeile gilt nur, wenn auch die gilt, von der sie abhängt.
    readonly property var bedingungen: {
        const b = {};
        for (const s of katalog) for (const t of s.teile) for (const o of t.optionen || []) b[o.id] = o.wenn;
        return b;
    }
    function gilt(wenn) {
        if (!wenn) {
            return true;
        }
        if (wenn.includes("|")) {
            return wenn.split("|").some(gilt);
        }
        if (wenn.includes("!=")) {
            const [k, w] = wenn.split("!=");
            return String(R.werte[k]) !== w && gilt(bedingungen[k]);
        }
        const [k, w] = wenn.split("=");
        return (w === undefined ? R.werte[k] === true : String(R.werte[k]) === w) && gilt(bedingungen[k]);
    }

    Keys.onPressed: e => {
        if (e.key === Qt.Key_F && e.modifiers & Qt.ControlModifier || e.text.length === 1 && /[\p{L}\d]/u.test(e.text) && !(e.modifiers & ~Qt.ShiftModifier)) {
            eingabe.forceActiveFocus();
            if (!(e.modifiers & Qt.ControlModifier)) {
                eingabe.insert(eingabe.length, e.text);
            }
            e.accepted = true;
        }
    }

    Rectangle {
        id: spalte
        width: rahmen.nurbilder ? 68 : 278
        height: parent.height
        color: Qt.alpha(Thema.text, .045)
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: rahmen.schmal ? 8 : 12
            spacing: 10
            Eingabe {
                id: eingabe
                property bool gerufen: false
                visible: !rahmen.schmal || gerufen || text !== ""
                onActiveFocusChanged: if (!activeFocus) gerufen = false
                Layout.fillWidth: true
                focus: true
                placeholderText: "Einstellung suchen"
                Accessible.name: "Einstellung suchen"
                Keys.onDownPressed: rahmen.treffer.length ? fund.incrementCurrentIndex() : rahmen.schritt(1)
                Keys.onUpPressed: rahmen.treffer.length ? fund.decrementCurrentIndex() : rahmen.schritt(-1)
                Keys.onEscapePressed: text = ""
                onTextChanged: fund.currentIndex = 0
                onAccepted: {
                    const t = rahmen.treffer[fund.currentIndex];
                    if (t) rahmen.gehe(t.seite, t.option);
                }
            }
            Bildknopf { visible: rahmen.schmal && !eingabe.visible; bild: "lupe"; text: "Suchen"; Layout.alignment: Qt.AlignHCenter; onClicked: { eingabe.gerufen = true; eingabe.forceActiveFocus(); } }
            Rollfeld {
                Layout.fillWidth: true
                Layout.fillHeight: true
                ListView {
                    id: bereiche
                    clip: true
                    model: rahmen.seiten
                    // Die Seite bestimmt die Zeile, nie umgekehrt: Eine neue Liste setzt currentIndex sonst auf 0 und wechselt die Seite.
                    keyNavigationEnabled: false
                    Keys.onDownPressed: rahmen.schritt(1)
                    Keys.onUpPressed: rahmen.schritt(-1)
                    readonly property int stelle: rahmen.seiten.findIndex(s => s.id === rahmen.seite)
                    function hin() { for (let i = 0; i < 2; i++) { forceLayout(); stelle > 0 && stelle === count - 1 ? positionViewAtEnd() : stelle > 0 ? positionViewAtIndex(stelle, ListView.Contain) : positionViewAtBeginning(); } }      // zweimal: erst dabei entstehen die Zeilen, deren Höhe zählt
                    onStelleChanged: gleich.restart()
                    onModelChanged: gleich.restart()
                    Timer { id: gleich; interval: 40; onTriggered: bereiche.hin() }     // erst dann stehen die Höhen der Zeilen fest
                    highlightFollowsCurrentItem: false      // rollt sonst nicht immer bis zum gewählten Bereich
                    spacing: 2
                    delegate: Column {
                        id: eintrag
                        required property var modelData
                        required property int index
                        readonly property bool neu: index === 0 || rahmen.seiten[index - 1].gruppe !== modelData.gruppe
                        width: bereiche.width - 8
                        height: 38 + (rahmen.nurbilder ? 1 : neu ? kopf.implicitHeight : 0)      // sofort richtig, sonst rollt die Liste zu kurz
                        Schrift {
                            id: kopf
                            visible: eintrag.neu && !rahmen.nurbilder
                            text: eintrag.modelData.gruppe
                            leftPadding: 10; topPadding: eintrag.index ? 14 : 2; bottomPadding: 6
                            color: Thema.neben
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                        }
                        Rectangle { visible: eintrag.neu && rahmen.nurbilder && eintrag.index > 0; width: parent.width; height: 1; color: Qt.alpha(Thema.text, .15) }
                        Zeile {
                            width: parent.width
                            height: 38
                            text: eintrag.modelData.name
                            highlighted: rahmen.seite === eintrag.modelData.id
                            onClicked: rahmen.gehe(eintrag.modelData.id, "")
                            contentItem: RowLayout {
                                spacing: 12
                                Bild { Layout.preferredWidth: 19; Layout.preferredHeight: 19; zeichen: eintrag.modelData.bild; farbe: rahmen.seite === eintrag.modelData.id ? Qt.tint(Thema.text, Qt.alpha(Thema.akzent, .35)) : Thema.text }
                                Schrift { visible: !rahmen.nurbilder; Layout.fillWidth: true; text: eintrag.modelData.name; elide: Text.ElideRight; font.weight: rahmen.seite === eintrag.modelData.id ? Font.DemiBold : Font.Normal }
                            }
                            Rectangle { visible: parent.highlighted; x: 0; anchors.verticalCenter: parent.verticalCenter; width: 3; height: 18; radius: 2; color: Thema.akzent }
                            Kurzhinweis { visible: rahmen.nurbilder && parent.hovered; text: eintrag.modelData.name; delay: 300 }
                        }
                    }
                }
            }
            Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Qt.alpha(Thema.text, .1) }
            Umschalter {
                id: bastelschalter
                visible: !rahmen.nurbilder
                Layout.fillWidth: true          // längere Übersetzungen brechen um, statt die Spalte zu verbreitern
                Layout.leftMargin: rahmen.nurbilder ? 0 : 8
                text: rahmen.nurbilder ? "" : "Für Experten: alles zeigen"
                Accessible.name: "Für Experten: alles zeigen"
                checked: rahmen.bastler
                onToggled: R.setze("rastona.erweitert", checked)
                Connections { target: rahmen; function onBastlerChanged() { bastelschalter.checked = rahmen.bastler; } }
            }
        }
    }

    // Suchergebnisse liegen über dem Bereich.
    Rollfeld {
        visible: eingabe.text.trim() !== ""
        anchors { left: spalte.right; right: parent.right; top: parent.top; bottom: parent.bottom; margins: 24 }
        ListView {
            id: fund
            clip: true
            model: rahmen.treffer
            spacing: 2
            header: Schrift { text: fund.count ? "Gefunden" : "Dazu finde ich nichts. Versuch ein anderes Wort."; font.pixelSize: 20; font.weight: Font.DemiBold; bottomPadding: 12 }
            delegate: Zeile {
                id: zeile
                required property var modelData
                required property int index
                width: fund.width - 12
                text: modelData.name
                highlighted: fund.currentIndex === index
                onClicked: rahmen.gehe(modelData.seite, modelData.option)
                contentItem: RowLayout {
                    spacing: 12
                    Bild { Layout.preferredWidth: 22; Layout.preferredHeight: 22; zeichen: zeile.modelData.bild }
                    ColumnLayout {
                        spacing: 1
                        Schrift { Layout.fillWidth: true; text: zeile.modelData.name; elide: Text.ElideRight }
                        Schrift { Layout.fillWidth: true; text: zeile.modelData.text; color: Thema.neben; font.pixelSize: 13; elide: Text.ElideRight }
                    }
                }
            }
        }
    }

    Rollfeld {
        id: blatt
        visible: eingabe.text.trim() === ""
        anchors { left: spalte.right; right: parent.right; top: parent.top; bottom: leiste.top }
        contentWidth: availableWidth
        Column {
            id: stapel
            width: Math.min(blatt.availableWidth - 48, rahmen.seite === "aussehen" ? 900 : 780)
            x: Math.max(24, (blatt.availableWidth - width) / 2)
            topPadding: 24
            bottomPadding: 30
            spacing: 20
            Schrift { text: rahmen.jetzt.name; font.pixelSize: 24; font.weight: Font.DemiBold }
            Repeater {
                model: rahmen.jetzt.teile
                Loader {
                    id: teil
                    required property var modelData
                    width: stapel.width
                    active: rahmen.alles || !rahmen.teilFein(modelData)
                    visible: active && (!item || item.zeigen !== false)
                    onLoaded: if (modelData.mehr) item.alles = Qt.binding(() => rahmen.alles)
                    source: modelData.block ? modelData.block + ".qml" : ""
                    sourceComponent: modelData.block ? undefined : modelData.skinoptionen ? skinkarte : modelData.liste ? listenkarte : optionskarte
                    Component {
                        id: optionskarte
                        Karte {
                            titel: teil.modelData.titel || ""
                            Repeater {
                                model: teil.modelData.optionen
                                Stellzeile {
                                    required property var modelData
                                    required property int index
                                    width: parent.width
                                    z_: modelData
                                    strich: index > 0
                                    visible: (rahmen.alles || !rahmen.tief(modelData)) && rahmen.gilt(modelData.wenn)
                                    wert: R.werte[modelData.id]
                                    ruecksetzbar: JSON.stringify(wert) !== JSON.stringify(R.vorgaben[modelData.id])
                                    gesucht: rahmen.gesucht === modelData.id
                                    onGeaendert: neu => R.setze(modelData.id, neu)
                                    onZurueck: R.zuruecksetzen(modelData.id)
                                    onGesuchtChanged: if (gesucht) zeig.restart()
                                    Timer { id: zeig; interval: 80; running: parent.gesucht; onTriggered: blatt.contentItem.contentY = Math.max(0, Math.min(parent.mapToItem(stapel, 0, 0).y - 120, stapel.height - blatt.height)) }
                                }
                            }
                        }
                    }
                    Component {
                        id: listenkarte
                        Listenkarte { titel: teil.modelData.titel; liste: teil.modelData.liste; leer: teil.modelData.leer || "" }
                    }
                    Component {
                        id: skinkarte
                        Karte {
                            titel: teil.modelData.titel
                            Repeater {
                                model: rahmen.skinoptionen.filter(o => teil.modelData.skinoptionen.includes(o.id))
                                Stellzeile {
                                    required property var modelData
                                    required property int index
                                    width: parent.width
                                    strich: index > 0
                                    z_: Object.assign({}, modelData, { werte: Object.entries(modelData.werte || {}) })
                                    wert: modelData.id in K.skin.geaendert ? K.skin.geaendert[modelData.id] : K.skin.standard[modelData.id]
                                    onGeaendert: neu => { K.anpassen(modelData.id, neu); if (modelData.loslassen) zeigSkin.restart(); }       // Die Seite wächst mit; die Zeile bleibt im Bild.
                                    gesucht: rahmen.gesucht === "skin:" + modelData.id
                                    onGesuchtChanged: if (gesucht) zeigSkin.restart()
                                    Timer { id: zeigSkin; interval: 120; running: parent.gesucht; onTriggered: blatt.contentItem.contentY = Math.max(0, Math.min(parent.mapToItem(stapel, 0, 0).y - 120, stapel.height - blatt.height)) }
                                }
                            }
                        }
                    }
                }
            }
            Knopf {
                visible: rahmen.hatMehr && !rahmen.bastler
                bild: rahmen.mehr ? "hoch" : "runter"
                text: rahmen.mehr ? "Weniger zeigen" : "Erweitert"
                onClicked: rahmen.mehr = !rahmen.mehr
            }
        }
    }

    // Neue Bildschirmeinstellungen gelten erst nach dem Bestätigen.
    Rectangle {
        id: leiste
        readonly property bool fragt: Schirme.frist > 0
        readonly property bool offen: fragt || rahmen.seite === "bildschirm" && (Schirme.anders || Schirme.meldung !== "")
        anchors { left: spalte.right; right: parent.right; bottom: parent.bottom }
        height: offen ? innen.implicitHeight + 24 : 0
        clip: true
        visible: offen          // sonst finden Vorlesen und „Eine Taste genügt“ die Knöpfe darin
        color: Qt.tint(Thema.grund, Qt.alpha(Thema.akzent, .16))
        onFragtChanged: if (fragt) ja.forceActiveFocus()
        Keys.onEscapePressed: if (fragt) Schirme.zurueck()
        RowLayout {
            id: innen
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 20 }
            spacing: 10
            Schrift {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: leiste.fragt ? "Siehst du alles gut? Sonst kommt in " + Schirme.frist + " Sekunden das alte Bild zurück."
                    : Schirme.meldung || "Noch nicht übernommen."
            }
            Knopf { visible: leiste.fragt; text: "Zurück"; onClicked: Schirme.zurueck() }
            Knopf { id: ja; visible: leiste.fragt; text: "So behalten"; betont: true; onClicked: Schirme.behalten() }
            Knopf { visible: !leiste.fragt; text: "Verwerfen"; onClicked: Schirme.verwerfen() }
            Knopf { visible: !leiste.fragt && Schirme.anders; text: "Anwenden"; betont: true; onClicked: Schirme.anwenden() }
        }
    }
}
