import QtQuick
import QtQuick.Layouts
import ".."

// Die Übersicht als Weg: Jede Station ist ein Kapitel. Oben Funki, die Stufe und die Kurse.
Rollfeld {
    id: karte
    property var daten: ({ kapitel: [], kurse: [] })
    property var lohn: ({ stufen: [] })
    property var b: ({ je: {}, kurse: {} })
    property string kurs: ""
    property var offen: null                // freigegebene Kapitel, null: alle
    property string du: ""
    property bool angefangen: false
    signal nimm(int kapitel)                // Platz in daten.kapitel
    signal los()
    signal erfolge()
    signal kursGewaehlt(string id)
    signal einrichten()
    readonly property bool spiel: Anfang.spiel
    readonly property var stationen: daten.kapitel.map((k, i) => Object.assign({ platz: i }, k)).filter(k => k.kurs === kurs)
    readonly property bool alles: stationen.every(k => b.je[k.id] > 0)
    readonly property int dran: { const i = stationen.findIndex(k => !b.je[k.id] && frei(k.id)); return i; }
    readonly property bool gesperrt: !alles && dran < 0
    readonly property var stufe: lohn.stufen[b.stufe] || ({ name: "", bild: "stern" })
    function frei(id) { return offen === null || offen.includes(id); }
    readonly property bool zugabe: daten.kurse.some(k => k.id === kurs && k.zugabe === true)
    readonly property var danach: alles && !zugabe ? daten.kurse.find(k => k.id !== kurs && !k.zugabe && b.kurse[k.id].fertig < b.kurse[k.id].kapitel) || null : null
    property string zu: ""                  // eben angeklicktes, noch nicht freigegebenes Kapitel
    onVisibleChanged: zu = ""
    onKursChanged: zu = ""
    function waehle() { (danach ? naechster : knopf).forceActiveFocus(); }

    Column {
        width: karte.width - 12
        spacing: 16

        // ---- Funki sagt etwas, rechts die Stufe
        RowLayout {
            width: parent.width
            spacing: 16
            Funki { Layout.preferredWidth: 100; Layout.preferredHeight: 100 }
            Column {
                Layout.fillWidth: true
                spacing: 6
                Satz { width: parent.width; px: 26; font.weight: Font.Bold; text: karte.alles ? "Geschafft, " + karte.du + "! Du kennst dich jetzt aus." : karte.angefangen ? "Schön, dass du weitermachst, " + karte.du + "!" : "Hallo " + karte.du + "! Ich bin Funki und begleite dich." }
                Satz { width: parent.width; px: 17; color: karte.zu ? Thema.akzent : Thema.neben; text: karte.zu ? "„" + karte.zu + "“ ist noch zu. Deine Lehrkraft gibt es später frei." : karte.gesperrt ? "Die nächsten Kapitel gibt deine Lehrkraft frei. Bis dahin kannst du alles wiederholen." : karte.alles ? "Du kannst jedes Kapitel wiederholen, so oft du magst." : "Ganz in Ruhe, Schritt für Schritt. Kaputt machst du dabei nichts." }
            }
            Rectangle {
                id: stand
                visible: karte.spiel
                Layout.preferredWidth: Anfang.gross ? 290 : 240; Layout.preferredHeight: werte.height + 26
                radius: Thema.karte
                color: Qt.alpha("#f2b134", maus.containsMouse ? .26 : .16)
                border.width: activeFocus ? 3 : 1
                border.color: activeFocus ? Thema.akzent : Qt.alpha("#f2b134", .6)
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: "Meine Erfolge. Stufe " + karte.stufe.name + ", " + karte.b.sterne + " von " + karte.b.moeglich + " Sternen"
                Accessible.onPressAction: karte.erfolge()
                Keys.onReturnPressed: karte.erfolge()
                Keys.onEnterPressed: karte.erfolge()
                Keys.onSpacePressed: karte.erfolge()
                Column {
                    id: werte
                    x: 16; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 32
                    spacing: 6
                    RowLayout {
                        width: parent.width
                        Bild { Layout.preferredWidth: 26; Layout.preferredHeight: 26; zeichen: karte.stufe.bild; farbe: Thema.text.hslLightness > .5 ? "#f2b134" : "#a86f00" }
                        Satz { Layout.fillWidth: true; px: 18; font.weight: Font.Bold; elide: Text.ElideRight; wrapMode: Text.NoWrap; text: karte.stufe.name }
                    }
                    RowLayout {
                        width: parent.width
                        Bild { Layout.preferredWidth: 20; Layout.preferredHeight: 20; zeichen: "sternvoll"; farbe: "#f2b134" }
                        Satz { px: 17; font.weight: Font.Bold; wrapMode: Text.NoWrap; text: karte.b.sterne || 0 }
                        Balken { Layout.fillWidth: true; farbe: "#f2b134"; teil: karte.b.sterne / Math.max(1, karte.b.sterne + karte.b.bis) }
                    }
                    Satz { width: parent.width; px: 14; color: Thema.neben; text: karte.b.bis > 1 ? "Noch " + karte.b.bis + " Sterne bis zur nächsten Stufe" : karte.b.bis === 1 ? "Noch 1 Stern bis zur nächsten Stufe" : "Höchste Stufe erreicht" }
                }
                MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: karte.erfolge() }
            }
        }

        // ---- Weitermachen und Kurse
        Flow {
            width: parent.width
            spacing: 12
            Taster {
                id: naechster
                visible: karte.danach !== null
                betont: true
                bild: "vor"; px: 20
                text: karte.danach ? "Weiter: Kurs " + karte.danach.name : ""
                onClicked: { karte.kursGewaehlt(karte.danach.id); knopf.forceActiveFocus(); }
            }
            Taster {
                id: knopf
                visible: karte.danach === null
                betont: true
                bild: karte.alles || karte.gesperrt ? "neustart" : "spiel"; px: 20
                text: karte.alles || karte.gesperrt ? "Von vorn" : karte.angefangen ? "Weitermachen" : "Anfangen"
                onClicked: karte.los()
            }
            Repeater {
                model: karte.daten.kurse.length > 1 ? karte.daten.kurse : []
                Taster {
                    required property var modelData
                    readonly property var s: karte.b.kurse[modelData.id] || ({ fertig: 0, kapitel: 0 })
                    readonly property bool hier: modelData.id === karte.kurs
                    bild: modelData.bild
                    px: 17; padding: 12
                    text: "Kurs " + modelData.name + ": " + s.fertig + " von " + s.kapitel
                    Accessible.name: text + (hier ? ", ausgewählt" : "")
                    background: Rectangle {
                        radius: Thema.kaertchen
                        color: Qt.alpha(parent.hier ? Thema.akzent : Thema.text, parent.hier ? .22 : parent.hovered ? .14 : .06)
                        border.width: parent.activeFocus ? 3 : parent.hier ? 2 : 1
                        border.color: parent.activeFocus ? Thema.text : parent.hier ? Thema.akzent : Qt.alpha(Thema.text, .2)
                    }
                    onClicked: karte.kursGewaehlt(modelData.id)
                }
            }
            Taster { visible: Anfang.rundgangOffen && karte.alles && !Schule.an; text: "Weiter zum Einrichten"; onClicked: karte.einrichten() }
        }

        // ---- Der Weg
        Item {
            id: weg
            width: parent.width
            readonly property int spalten: Math.max(2, Math.min(7, Math.floor(width / (Anfang.gross ? 190 : 150))))
            readonly property real breit: width / spalten
            readonly property real hoch: Anfang.gross ? 196 : 164
            height: Math.ceil(karte.stationen.length / spalten) * hoch + 26
            function ort(i) {
                const r = Math.floor(i / spalten), s = i % spalten, sp = r % 2 ? spalten - 1 - s : s;
                return Qt.point((sp + .5) * breit, r * hoch + 48 + (sp % 2 ? 20 : 0));
            }
            Canvas {
                id: spur
                anchors.fill: parent
                readonly property var malt: [karte.stationen, karte.b, weg.breit, weg.hoch, Thema.akzent, Thema.text]
                onMaltChanged: requestPaint()
                onPaint: {
                    const c = getContext("2d");
                    c.reset();
                    c.lineCap = "round";
                    for (let i = 1; i < karte.stationen.length; i++) {
                        const a = weg.ort(i - 1), z = weg.ort(i), fertig = karte.b.je[karte.stationen[i - 1].id] > 0;
                        const quer = Math.abs(a.x - z.x) > 1;
                        c.beginPath();
                        c.moveTo(a.x, a.y);
                        if (quer) c.bezierCurveTo((a.x + z.x) / 2, a.y, (a.x + z.x) / 2, z.y, z.x, z.y);
                        else { const aus = (a.x > width / 2 ? 1 : -1) * Math.min(weg.breit * .62, 78); c.bezierCurveTo(a.x + aus, a.y + 10, z.x + aus, z.y - 10, z.x, z.y); }
                        c.lineWidth = 12;
                        c.strokeStyle = fertig ? Qt.alpha(Thema.akzent, .75) : Qt.alpha(Thema.text, .13);
                        c.stroke();
                    }
                }
            }
            Repeater {
                model: karte.stationen
                Item {
                    id: st
                    required property var modelData
                    required property int index
                    readonly property int sterne: karte.b.je[modelData.id] || 0
                    readonly property bool frei: karte.frei(modelData.id)
                    readonly property bool dran: index === karte.dran
                    readonly property point ort: weg.ort(index)
                    width: weg.breit - 8; height: weg.hoch
                    x: ort.x - width / 2; y: ort.y - 40
                    function nimm() { if (frei) karte.nimm(modelData.platz); else { karte.zu = modelData.name; karte.contentItem.contentY = 0; } }
                    activeFocusOnTab: frei
                    Accessible.role: Accessible.Button
                    Accessible.name: "Kapitel " + (index + 1) + ": " + modelData.name + ". " + modelData.kurz + (!frei ? ". Noch nicht freigegeben" : sterne ? (karte.spiel ? ". Geschafft mit " + sterne + " von 3 Sternen" : ". Geschafft") : "")
                    Accessible.onPressAction: nimm()
                    Keys.onReturnPressed: nimm()
                    Keys.onEnterPressed: nimm()
                    Keys.onSpacePressed: nimm()
                    Rectangle {
                        id: kreis
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 80; height: 80; radius: 40
                        color: st.sterne ? Thema.akzent : Thema.grund
                        border.width: st.activeFocus ? 5 : st.dran ? 4 : 2
                        border.color: st.activeFocus ? Thema.text : st.dran ? Thema.akzent : st.sterne ? Qt.lighter(Thema.akzent, 1.25) : Qt.alpha(Thema.text, .3)
                        opacity: st.frei ? 1 : .6
                        scale: maus2.containsMouse && st.frei ? 1.07 : 1
                        Behavior on scale { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
                        Rectangle {
                            visible: st.dran
                            anchors.centerIn: parent
                            width: 80; height: 80; radius: 40
                            color: "transparent"
                            border.width: 3; border.color: Thema.akzent
                            SequentialAnimation on scale { running: st.dran && karte.visible && Thema.dauer > 0; loops: 6; NumberAnimation { from: 1; to: 1.3; duration: 1100; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } PauseAnimation { duration: 500 } }
                            SequentialAnimation on opacity { running: st.dran && karte.visible && Thema.dauer > 0; loops: 6; NumberAnimation { from: .8; to: 0; duration: 1100 } PauseAnimation { duration: 500 } }
                        }
                        Bild { anchors.centerIn: parent; width: 38; height: 38; zeichen: st.frei ? st.modelData.bild : "schloss"; farbe: st.sterne ? Thema.akzenttext : st.frei ? Thema.akzent : Thema.neben; strich: 1.5 }
                    }
                    Rectangle {
                        visible: karte.spiel ? st.frei : st.sterne > 0
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 66
                        width: karte.spiel ? 66 : 28; height: karte.spiel ? 24 : 28; radius: height / 2
                        color: Thema.grund
                        border.width: 1; border.color: Qt.alpha(Thema.text, .18)
                        Sterne { visible: karte.spiel; anchors.centerIn: parent; zahl: st.sterne; px: 17 }
                        Bild { visible: !karte.spiel; anchors.centerIn: parent; width: 18; height: 18; zeichen: "haken"; farbe: Thema.akzent }
                    }
                    Satz { y: 96; width: parent.width; style: Text.Outline; styleColor: Thema.grund; horizontalAlignment: Text.AlignHCenter; px: 15; font.weight: st.dran ? Font.Bold : Font.DemiBold; maximumLineCount: 2; elide: Text.ElideRight; color: st.frei ? Thema.text : Thema.neben; text: (st.index + 1) + ". " + st.modelData.name }
                    MouseArea { id: maus2; anchors.fill: parent; hoverEnabled: true; cursorShape: st.frei ? Qt.PointingHandCursor : Qt.ArrowCursor; onClicked: st.nimm() }
                }
            }
        }
        Umschalter {
            id: schalter
            visible: !Schule.an
            text: "Sterne und Abzeichen zeigen"
            contentItem: Satz { text: schalter.text; px: 16; leftPadding: 54; verticalAlignment: Text.AlignVCenter }
            checked: Anfang.spiel
            onToggled: Anfang.spiel = checked
        }
    }
}
