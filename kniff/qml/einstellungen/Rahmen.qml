import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."

// Links Suche und Bereiche, rechts der gewählte Bereich. Wer lostippt, sucht.
FocusScope {
    id: rahmen
    readonly property var seiten: R.seiten
    property string seite: "bildschirm"
    property string gesucht: ""         // Einstellung, die aus der Suche kommt und kurz aufleuchtet
    readonly property var jetzt: seiten.find(s => s.id === seite) || seiten[0]
    readonly property bool schmal: width < 760
    readonly property var treffer: eingabe.text.trim() ? R.suche(eingabe.text) : []

    function gehe(ziel, option) {
        if (seiten.some(s => s.id === ziel)) {
            seite = ziel;
        }
        gesucht = option || "";
        eingabe.text = "";
        lies();
    }
    function lies() {
        Auskunft.zeige(jetzt.teile.filter(t => t.liste).map(t => t.liste));
    }
    onSeiteChanged: { blatt.contentItem.contentY = 0; lies(); }

    // Eine Zeile gilt nur, wenn auch die gilt, von der sie abhängt.
    readonly property var bedingungen: {
        const b = {};
        for (const s of seiten) for (const t of s.teile) for (const o of t.optionen || []) b[o.id] = o.wenn;
        return b;
    }
    function gilt(wenn) {
        if (!wenn) {
            return true;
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
        width: rahmen.schmal ? 60 : 262
        height: parent.height
        color: Qt.alpha(Thema.text, .045)
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: rahmen.schmal ? 8 : 12
            spacing: 10
            Eingabe {
                id: eingabe
                visible: !rahmen.schmal || activeFocus || text !== ""
                Layout.fillWidth: true
                focus: true
                placeholderText: "Einstellung suchen"
                Accessible.name: "Einstellung suchen"
                Keys.onDownPressed: rahmen.treffer.length ? fund.incrementCurrentIndex() : bereiche.incrementCurrentIndex()
                Keys.onUpPressed: rahmen.treffer.length ? fund.decrementCurrentIndex() : bereiche.decrementCurrentIndex()
                Keys.onEscapePressed: text = ""
                onTextChanged: fund.currentIndex = 0
                onAccepted: {
                    const t = rahmen.treffer[fund.currentIndex];
                    if (t) rahmen.gehe(t.seite, t.option);
                }
            }
            Bildknopf { visible: rahmen.schmal && !eingabe.visible; bild: "lupe"; text: "Suchen"; Layout.alignment: Qt.AlignHCenter; onClicked: { eingabe.visible = true; eingabe.forceActiveFocus(); } }
            Rollfeld {
                Layout.fillWidth: true
                Layout.fillHeight: true
                ListView {
                    id: bereiche
                    clip: true
                    model: rahmen.seiten
                    currentIndex: rahmen.seiten.findIndex(s => s.id === rahmen.seite)
                    onCurrentIndexChanged: {
                        if (currentIndex < 0) return;
                        rahmen.seite = rahmen.seiten[currentIndex].id;
                        Qt.callLater(() => currentIndex ? positionViewAtIndex(currentIndex, ListView.Contain) : positionViewAtBeginning());
                    }
                    highlightFollowsCurrentItem: false      // rollt sonst nicht immer bis zum gewählten Bereich
                    spacing: 2
                    delegate: Column {
                        id: eintrag
                        required property var modelData
                        required property int index
                        readonly property bool neu: index === 0 || rahmen.seiten[index - 1].gruppe !== modelData.gruppe
                        width: bereiche.width - (rahmen.schmal ? 0 : 8)
                        Schrift {
                            visible: eintrag.neu && !rahmen.schmal
                            text: eintrag.modelData.gruppe
                            leftPadding: 10; topPadding: eintrag.index ? 14 : 2; bottomPadding: 5
                            color: Thema.neben
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }
                        Rectangle { visible: eintrag.neu && rahmen.schmal && eintrag.index > 0; width: parent.width; height: 1; color: Qt.alpha(Thema.text, .15) }
                        Zeile {
                            width: parent.width
                            height: 38
                            text: eintrag.modelData.name
                            highlighted: rahmen.seite === eintrag.modelData.id
                            onClicked: rahmen.gehe(eintrag.modelData.id, "")
                            contentItem: RowLayout {
                                spacing: 12
                                Bild { Layout.preferredWidth: 19; Layout.preferredHeight: 19; zeichen: eintrag.modelData.bild; farbe: rahmen.seite === eintrag.modelData.id ? Qt.tint(Thema.text, Qt.alpha(Thema.akzent, .35)) : Thema.text }
                                Schrift { visible: !rahmen.schmal; Layout.fillWidth: true; text: eintrag.modelData.name; elide: Text.ElideRight; font.weight: rahmen.seite === eintrag.modelData.id ? Font.DemiBold : Font.Normal }
                            }
                            Rectangle { visible: parent.highlighted; x: 0; anchors.verticalCenter: parent.verticalCenter; width: 3; height: 18; radius: 2; color: Thema.akzent }
                            ToolTip { visible: rahmen.schmal && parent.hovered; text: eintrag.modelData.name; delay: 300 }
                        }
                    }
                }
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
            header: Schrift { text: fund.count ? "Gefunden" : "Dazu finde ich nichts. Versuch ein anderes Wort."; font.pixelSize: 21; font.weight: Font.DemiBold; bottomPadding: 14 }
            delegate: Zeile {
                id: zeile
                required property var modelData
                required property int index
                width: fund.width - 12
                text: modelData.name
                highlighted: fund.currentIndex === index
                onClicked: rahmen.gehe(modelData.seite, modelData.option)
                contentItem: RowLayout {
                    spacing: 14
                    Bild { Layout.preferredWidth: 22; Layout.preferredHeight: 22; zeichen: zeile.modelData.bild }
                    ColumnLayout {
                        spacing: 1
                        Schrift { Layout.fillWidth: true; text: zeile.modelData.name; elide: Text.ElideRight }
                        Schrift { Layout.fillWidth: true; text: zeile.modelData.text; color: Thema.neben; font.pixelSize: 12; elide: Text.ElideRight }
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
            topPadding: 22
            bottomPadding: 30
            spacing: 20
            Schrift { text: rahmen.jetzt.name; font.pixelSize: 26; font.weight: Font.DemiBold }
            Repeater {
                model: rahmen.jetzt.teile
                Loader {
                    id: teil
                    required property var modelData
                    width: stapel.width
                    visible: !item || item.zeigen !== false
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
                                    visible: rahmen.gilt(modelData.wenn)
                                    wert: R.werte[modelData.id]
                                    ruecksetzbar: JSON.stringify(wert) !== JSON.stringify(modelData.vor)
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
                                model: [].concat(...K.optionen.map(g => g.optionen)).filter(o => teil.modelData.skinoptionen.includes(o.id))
                                Stellzeile {
                                    required property var modelData
                                    required property int index
                                    width: parent.width
                                    strich: index > 0
                                    z_: Object.assign({}, modelData, { werte: Object.entries(modelData.werte || {}) })
                                    wert: modelData.id in K.skin.geaendert ? K.skin.geaendert[modelData.id] : K.skin.standard[modelData.id]
                                    onGeaendert: neu => K.anpassen(modelData.id, neu)
                                }
                            }
                        }
                    }
                }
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
