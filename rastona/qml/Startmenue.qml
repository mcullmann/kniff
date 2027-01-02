import QtQuick
import QtQuick.Layouts

// Aufgeteilt wie in Windows 10: links alle Programme von A bis Z, rechts Kacheln. Wer lostippt, sucht.
Klappfenster {
    id: menue
    readonly property string art: K.skin.werte.startkacheln
    readonly property bool sucht: eingabe.text !== ""
    readonly property int ecken: Math.min(K.skin.symbole.radius, 12)
    property date jetzt: new Date()
    readonly property string gruss: { const h = jetzt.getHours(); return h < 5 ? "Hallo" : h >= 18 ? "Guten Abend" : h < 11 ? "Guten Morgen" : "Guten Tag"; }
    auf: K.modus === "start"
    platz: "anfang"
    readonly property var w: K.skin.werte
    readonly property int k: w.kachelgroesse
    readonly property bool voll: w.startgroesse === "voll"
    readonly property bool liste_da: w.startliste || sucht || art === "keine"
    readonly property int listenbreite: w.startgroesse === "klein" ? 230 : w.startgroesse === "normal" ? 290 : 340
    readonly property int spalten: voll ? 0 : w.startgroesse === "klein" ? 2 : w.startgroesse === "normal" ? 3 : 5
    rollt: true
    breite: voll ? 9999 : 118 + (art === "keine" ? 314 : (w.startliste ? listenbreite + 18 : 0) + spalten * (k + 6))
    hoehe: voll ? 9999 : ({ klein: 470, normal: 600, gross: 760 })[w.startgroesse]
    onWeg: if (K.modus === "start") K.klappe_zu()
    onAufChanged: {
        eingabe.text = "";
        jetzt = new Date();
        liste.currentIndex = -1;       // ausgewählt ist erst etwas, wenn jemand sucht oder die Pfeiltasten nimmt
        liste.positionViewAtBeginning();
        eingabe.forceActiveFocus();
    }
    onActiveChanged: if (active) eingabe.forceActiveFocus()

    function kontext(wo, p) {
        const o = wo.mapToGlobal(wo.width / 2, wo.height / 2), kachel = K.istKachel(p.id), fest = K.istFest(p.id);
        if (p.id.startsWith("datei:")) {
            K.menueGezeigt({ zeilen: [{ name: "Öffnen", bild: "bild", tun: () => K.starte(p.id) }, { name: "Ordner dazu zeigen", bild: "ordner", tun: () => K.zeigeImOrdner(p.id) }] }, o.x, o.y);
            return;
        }
        K.menueGezeigt({ zeilen: [
            { name: kachel ? "Kachel entfernen" : "Als Kachel anheften", bild: "nadel", tun: () => K.kachel(p.id, !kachel) },
            { name: fest ? "Von der Leiste lösen" : "An die Leiste anheften", bild: "nadel", tun: () => K.hefteAn(p.id, !fest) }]
            .concat(p.id.startsWith("rastona-web-") ? [{ name: "Webseite ändern oder entfernen", bild: "zahnrad", tun: () => K.aendereWebseite(p.id) }] : []) }, o.x, o.y);
    }

    // Wie in Windows 10: links eine Schiene, deren Knöpfe bis an den Bildschirmrand reichen.
    Rectangle {
        id: schiene
        width: 88
        height: parent.height
        color: Qt.alpha(Thema.text, .05)
        Column {
            anchors.bottom: parent.bottom
            width: parent.width
            Repeater {
                model: [{ bild: "person", wort: "Konto", text: K.nutzer, tun: "einstellungen-konto", symbol: K.nutzerbild }, { bild: "ordner", wort: "Dateien", text: "Meine Dateien", tun: "dateien" },
                        { bild: "zahnrad", wort: "Einstellungen", text: "Alle Einstellungen", tun: "einstellungen" }, { bild: "schloss", wort: "Sperren", text: "Bildschirm sperren", tun: "sperren" },
                        { bild: "aus", wort: "Ausschalten", text: "Ausschalten, neu starten oder abmelden", tun: "ausschalten" }]
                Bildknopf {
                    id: weg
                    required property var modelData
                    width: schiene.width
                    height: 60
                    wort: modelData.wort
                    eckig: true
                    groesse: 22
                    bild: modelData.bild
                    symbol: modelData.symbol || ""
                    text: modelData.text
                    onClicked: K.tue(modelData.tun)
                }
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        anchors.leftMargin: schiene.width + 14
        spacing: 12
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
            onTextChanged: { liste.currentIndex = text ? 0 : -1; liste.ort = null; }
            onAccepted: liste.starte(liste.currentIndex)
        }
        RowLayout {
            spacing: 16
            Layout.fillWidth: true
            Layout.fillHeight: true
            Rollfeld {
                visible: menue.liste_da
                Layout.preferredWidth: menue.listenbreite
                Layout.fillWidth: menue.sucht || menue.art === "keine"
                Layout.fillHeight: true
                ListView {
                    id: liste
                    clip: true
                    // Wer tippt, lässt die Maus liegen: Was zufällig unter ihr erscheint, leuchtet erst, wenn sie sich bewegt.
                    property var ort: null
                    property bool zeigt: false
                    onOrtChanged: if (!ort) zeigt = false
                    HoverHandler { onPointChanged: { const p = point.scenePosition; if (liste.ort && (p.x !== liste.ort.x || p.y !== liste.ort.y)) liste.zeigt = true; if (!liste.ort) liste.ort = Qt.point(p.x, p.y); } }
                    readonly property var gewaehlt: currentIndex >= 0 && model[currentIndex] || null
                    Ansage { an: menue.visible && menue.sucht; text: liste.count === 0 ? "Dazu finde ich nichts." : liste.gewaehlt ? liste.gewaehlt.name + ", " + liste.gewaehlt.text : "" }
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
                            Layout.bottomMargin: 4
                            text: zeile.anfang
                            color: Thema.neben
                            font.weight: Font.Bold
                        }
                        Zeile {
                            id: knopf
                            Layout.fillWidth: true
                            highlighted: liste.currentIndex === zeile.index
                            hoverEnabled: !menue.sucht || liste.zeigt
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
                    Schrift { visible: liste.count === 0; x: 10; y: 10; width: parent.width - 20; wrapMode: Text.WordWrap; text: "Dazu finde ich nichts. Briefe und Fotos suchst du in „Dateien“."; color: Thema.neben }
                }
            }
            ColumnLayout {
                visible: menue.art !== "keine" && !menue.sucht
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 2
                Schrift { visible: menue.w.startgruss; text: menue.gruss; font.pixelSize: 24; font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideRight }
                Schrift { visible: menue.w.startgruss; text: K.nutzer + ", heute ist " + menue.jetzt.toLocaleDateString(Qt.locale("de_DE"), "dddd, d. MMMM"); color: Thema.neben; Layout.fillWidth: true; elide: Text.ElideRight; Layout.bottomMargin: 10 }
                Rollfeld {
                    id: rollen
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    contentWidth: availableWidth
                    Flow {
                        width: rollen.availableWidth + 6
                        spacing: 6
                        Repeater {
                            model: K.kacheln
                            delegate: Item {
                                id: platz
                                required property var modelData
                                required property int index
                                // Jede fünfte Kachel ist breit, das gibt dem Menü einen Rhythmus.
                                readonly property bool breit: index % 5 === 0
                                width: breit ? 2 * menue.k + 6 : menue.k
                                height: menue.k
                                readonly property bool bunt: menue.art === "bunt"
                                readonly property color ton: {
                                    const c = (K.bildstand, K.ton(modelData.bild));
                                    return !bunt || c.hsvSaturation < .18 ? Thema.akzent : c;
                                }
                                // Auf hellem Grund leuchtende Farben mit dunkler Schrift, auf dunklem Grund satte mit weißer: So bleibt jede Farbe lesbar.
                                readonly property bool hell: Thema.grund.hslLightness > .5
                                property real heller: zeiger.containsMouse ? 1 : 0
                                Behavior on heller { NumberAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
                                function stufe(wert, satt) {
                                    const mehr = .08 * heller;
                                    return hell ? Qt.hsva(ton.hsvHue, satt - mehr, 1, 1) : Qt.hsva(ton.hsvHue, Math.max(.55, ton.hsvSaturation), wert + mehr, 1);
                                }
                                Rectangle {
                                    id: flaeche
                                    anchors.fill: parent
                                    radius: menue.ecken
                                    scale: zeiger.pressed ? .97 : 1
                                    Behavior on scale { NumberAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
                                    color: Qt.alpha(Thema.text, zeiger.containsMouse ? .17 : .08)
                                    Behavior on color { ColorAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
                                    gradient: platz.bunt ? bunteFlaeche : null
                                    Gradient {
                                        id: bunteFlaeche
                                        GradientStop { position: 0; color: platz.stufe(.62, .34) }
                                        GradientStop { position: .72; color: platz.stufe(.40, .48) }
                                        GradientStop { position: 1; color: platz.stufe(.36, .50) }
                                    }
                                    border.width: activeFocus ? 2 : 1
                                    border.color: activeFocus ? Thema.akzent : platz.bunt && !platz.hell ? Qt.rgba(1, 1, 1, .16) : Qt.alpha(Thema.text, .12)
                                    activeFocusOnTab: true
                                    Keys.onReturnPressed: K.starte(platz.modelData.id)
                                    Keys.onSpacePressed: K.starte(platz.modelData.id)
                                    Accessible.role: Accessible.Button
                                    Accessible.name: platz.modelData.name
                                    Accessible.onPressAction: K.starte(platz.modelData.id)
                                    Bild { anchors.centerIn: parent; anchors.verticalCenterOffset: -10; width: Math.round(menue.k * .43); height: width; symbol: platz.modelData.bild }
                                    Schrift {
                                        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 8; leftMargin: 12 }
                                        text: platz.modelData.name
                                        color: !platz.bunt ? Thema.text : platz.hell ? "#1d1410" : "#ffffff"
                                        font.pixelSize: 13
                                        elide: Text.ElideRight
                                        // Lange Namen wie „LibreOffice Writer“ dürfen in eine zweite Zeile, wenn die Kachel hoch genug ist.
                                        wrapMode: Text.WordWrap
                                        maximumLineCount: menue.k >= 104 ? 2 : 1
                                        lineHeight: .95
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
            }
        }
    }
}
