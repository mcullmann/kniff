import QtQuick
import QtQuick.Layouts

// Aufgeteilt wie in Windows 10: links alle Programme von A bis Z, rechts Kacheln. Wer lostippt, sucht.
Klappfenster {
    id: menue
    readonly property string art: K.skin.werte.startkacheln
    readonly property bool sucht: eingabe.text !== ""
    readonly property int ecken: Math.min(K.skin.symbole.radius, 12)
    auf: K.modus === "start"
    platz: "anfang"
    breite: art === "keine" ? 340 : 760
    hoehe: 560
    onWeg: if (K.modus === "start") K.klappe_zu()
    onAufChanged: {
        eingabe.text = "";
        liste.currentIndex = 0;
        liste.positionViewAtBeginning();
        eingabe.forceActiveFocus();
    }
    onActiveChanged: if (active) eingabe.forceActiveFocus()

    function kontext(wo, p) {
        const o = wo.mapToGlobal(wo.width / 2, wo.height / 2), kachel = K.istKachel(p.id), fest = K.istFest(p.id);
        K.menueGezeigt({ zeilen: [
            { name: kachel ? "Kachel entfernen" : "Als Kachel anheften", bild: "nadel", tun: () => K.kachel(p.id, !kachel) },
            { name: fest ? "Von der Leiste lösen" : "An die Leiste anheften", bild: "nadel", tun: () => K.hefteAn(p.id, !fest) }] }, o.x, o.y);
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10
        Eingabe {
            id: eingabe
            Layout.fillWidth: true
            focus: true
            font.pixelSize: 16
            placeholderText: "Lostippen und finden"
            Accessible.name: "Suchen"
            Keys.onDownPressed: liste.incrementCurrentIndex()
            Keys.onUpPressed: liste.decrementCurrentIndex()
            Keys.onEscapePressed: text ? text = "" : K.klappe_zu()
            onTextChanged: liste.currentIndex = 0
            onAccepted: liste.starte(liste.currentIndex)
        }
        RowLayout {
            spacing: 14
            Layout.fillWidth: true
            Layout.fillHeight: true
            Rollfeld {
                Layout.preferredWidth: 316
                Layout.fillWidth: menue.sucht || menue.art === "keine"
                Layout.fillHeight: true
                ListView {
                    id: liste
                    clip: true
                    model: menue.sucht ? K.suche(eingabe.text) : K.alleProgramme
                    function starte(i) {
                        if (i >= 0 && i < count) {
                            K.starte(model[i].id);
                        }
                    }
                    delegate: ColumnLayout {
                        id: zeile
                        required property var modelData
                        required property int index
                        readonly property string anfang: buchstabe(modelData.name)
                        readonly property bool neu: !menue.sucht && (index === 0 || buchstabe(liste.model[index - 1].name) !== anfang)
                        function buchstabe(wort) {
                            const b = String(wort || "").charAt(0).toUpperCase().normalize("NFD").charAt(0);
                            return /[A-Z]/.test(b) ? b : "#";
                        }
                        width: liste.width - 12
                        spacing: 0
                        Schrift {
                            visible: zeile.neu
                            Layout.leftMargin: 10
                            Layout.topMargin: 6
                            Layout.bottomMargin: 3
                            text: zeile.anfang
                            color: Thema.neben
                            font.weight: Font.Bold
                        }
                        Zeile {
                            id: knopf
                            Layout.fillWidth: true
                            highlighted: liste.currentIndex === zeile.index
                            text: zeile.modelData.name
                            onClicked: liste.starte(zeile.index)
                            contentItem: RowLayout {
                                spacing: 10
                                Bild { Layout.preferredWidth: 26; Layout.preferredHeight: 26; symbol: zeile.modelData.bild }
                                Schrift { text: knopf.text; elide: Text.ElideRight; Layout.fillWidth: !menue.sucht }
                                Schrift {
                                    visible: menue.sucht
                                    Layout.fillWidth: true
                                    text: zeile.modelData.text
                                    elide: Text.ElideRight
                                    color: Thema.neben
                                }
                            }
                            TapHandler {
                                acceptedButtons: Qt.RightButton
                                onTapped: menue.kontext(knopf, zeile.modelData)
                            }
                        }
                    }
                    Schrift { visible: liste.count === 0; x: 10; y: 10; text: "Dazu finde ich kein Programm."; color: Thema.neben }
                }
            }
            Rollfeld {
                visible: menue.art !== "keine" && !menue.sucht
                Layout.fillWidth: true
                Layout.fillHeight: true
                GridView {
                    id: kacheln
                    clip: true
                    cellWidth: 100
                    cellHeight: 100
                    model: K.kacheln
                    delegate: Item {
                        id: platz
                        required property var modelData
                        width: kacheln.cellWidth
                        height: kacheln.cellHeight
                        readonly property color ton: {
                            const c = (K.bildstand, K.ton(modelData.bild));
                            return menue.art !== "bunt" || c.hsvSaturation < .18 ? Thema.akzent : c;
                        }
                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: 3
                            radius: menue.ecken
                            // Dunkel genug, dass weiße Schrift auf jeder Farbe lesbar bleibt
                            color: menue.art === "bunt" ? Qt.hsva(platz.ton.hsvHue, Math.max(.55, platz.ton.hsvSaturation), zeiger.containsMouse ? .5 : .42, 1)
                                                        : Qt.alpha(Thema.text, zeiger.containsMouse ? .18 : .09)
                            border.width: activeFocus ? 2 : 1
                            border.color: activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .22)
                            activeFocusOnTab: true
                            Keys.onReturnPressed: K.starte(platz.modelData.id)
                            Keys.onSpacePressed: K.starte(platz.modelData.id)
                            Accessible.role: Accessible.Button
                            Accessible.name: platz.modelData.name
                            Accessible.onPressAction: K.starte(platz.modelData.id)
                            Bild { anchors.horizontalCenter: parent.horizontalCenter; y: 14; width: 40; height: 40; symbol: platz.modelData.bild }
                            Schrift {
                                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 7 }
                                text: platz.modelData.name
                                color: menue.art === "bunt" ? "#ffffff" : Thema.text
                                font.pixelSize: 12
                                elide: Text.ElideRight
                                horizontalAlignment: Text.AlignHCenter
                            }
                        }
                        MouseArea {
                            id: zeiger
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            onClicked: e => e.button === Qt.RightButton ? menue.kontext(platz, platz.modelData) : K.starte(platz.modelData.id)
                        }
                    }
                }
            }
        }
        RowLayout {
            spacing: 8
            Bild { Layout.preferredWidth: 24; Layout.preferredHeight: 24; symbol: K.nutzerbild; zeichen: symbol === "" ? "person" : "" }
            Schrift { Layout.fillWidth: true; text: K.nutzer; elide: Text.ElideRight }
            Bildknopf { bild: "ordner"; text: "Meine Dateien"; onClicked: K.tue("dateien") }
            Bildknopf { bild: "zahnrad"; text: "Einstellungen"; onClicked: K.tue("einstellungen") }
            Bildknopf { bild: "schloss"; text: "Sperren"; onClicked: K.tue("sperren") }
            Bildknopf { bild: "aus"; text: "Ausschalten …"; onClicked: K.tue("ausschalten") }
        }
    }
}
