import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import "../dateien"

// Macht aus einer Webseite ein Programm: Adresse eintippen, Name und Bild ansehen, fertig.
Window {
    id: fenster
    readonly property var w: D.w
    readonly property string stand: w.stand
    readonly property var alleBrowser: JSON.parse(D.alleBrowser)
    readonly property var vorschlaege: JSON.parse(D.vorschlaege)
    readonly property var gewaehlt: alleBrowser.find(b => b.id === browser) || alleBrowser[0] || { art: "", name: "" }
    property string browser: ""
    property bool getrennt: false
    title: "Webseite als Programm"
    width: 580
    minimumWidth: 480
    height: 460
    minimumHeight: 320
    // Wächst mit dem Inhalt, schrumpft aber nicht: Sonst spränge der Knopf unten bei jedem Schritt woandershin.
    readonly property int noetig: Math.min(Screen.desktopAvailableHeight - 60, inhalt.implicitHeight + fuss.height + 46)
    onNoetigChanged: if (noetig > height) height = noetig
    color: F.rahmen
    visible: true
    onClosing: Qt.quit()
    onStandChanged: richte()
    Component.onCompleted: { adresse.text = w.adresse; richte(); }

    function richte() {
        if (stand === "start") {
            adresse.text = w.adresse;
            adresse.forceActiveFocus();
            adresse.selectAll();
        } else if (stand === "frage") {
            name.text = w.name;
            ort.text = w.adresse;
            browser = w.browser;
            getrennt = w.getrennt;
            leiste.an = true;
            name.forceActiveFocus();
            name.selectAll();
        } else if (stand === "fertig")
            weiter.forceActiveFocus();
    }
    function los() {
        if (stand === "start") D.suche(adresse.text);
        else if (stand === "frage") D.lege_an(name.text, ort.text, browser, getrennt, leiste.an);
        else if (stand === "fertig") D.oeffne(w.id);
        else if (stand === "weg") D.entferne();
    }
    Shortcut { sequence: "Esc"; onActivated: fenster.stand === "start" || fenster.stand === "fertig" ? fenster.close() : D.zurueck() }

    component Absatz: T { Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 14; lineHeight: 1.15 }
    component Titel: Absatz { font.pixelSize: 20; font.weight: Font.DemiBold; lineHeight: 1 }
    component Karte: Rectangle {
        default property alias kinder: innen.data
        Layout.fillWidth: true
        implicitHeight: innen.implicitHeight + 28
        radius: F.ecke; color: F.karte; border.color: F.linie
        ColumnLayout { id: innen; x: 16; y: 14; width: parent.width - 32; spacing: 10 }
    }
    component Seitenbild: Image {
        sourceSize: Qt.size(192, 192)
        fillMode: Image.PreserveAspectFit; smooth: true; mipmap: true
    }
    component Wahl: RowLayout {
        id: wahl
        property alias an: schalter.an
        property string text
        property string hilfe
        signal geklickt()
        spacing: 12
        Schalter { id: schalter; Accessible.name: wahl.text; onGeklickt: wahl.geklickt() }
        ColumnLayout {
            spacing: 1
            Absatz { text: wahl.text }
            Absatz { visible: text !== ""; text: wahl.hilfe; color: F.neben; font.pixelSize: 12 }
        }
    }

    Flickable {
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: fuss.top }
        contentHeight: inhalt.implicitHeight + 44
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ColumnLayout {
            id: inhalt
            x: 24; y: 22
            width: parent.width - 48
            spacing: 14

            // ---- Welche Seite?
            Titel { visible: fenster.stand === "start"; text: "Welche Webseite soll ein eigenes Programm werden?" }
            Absatz { visible: fenster.stand === "start"; color: F.neben; text: "Sie bekommt ein eigenes Fenster und einen Platz in der Leiste und im Startmenü." }
            Feld {
                id: adresse
                visible: fenster.stand === "start"
                Layout.fillWidth: true
                implicitHeight: 42
                font.pixelSize: 16
                placeholderText: "Adresse, zum Beispiel wikipedia.org"
                Accessible.name: "Adresse der Webseite"
                onAccepted: fenster.los()
            }
            Absatz { visible: text !== ""; color: F.akzentwort; font.weight: Font.DemiBold; text: w.zeile }
            Flow {
                visible: fenster.stand === "start"
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: fenster.vorschlaege
                    Knopf { required property var modelData; text: modelData.name; onClicked: D.suche(modelData.adresse) }
                }
            }
            Karte {
                visible: fenster.stand === "start" && w.ohne
                border { color: F.akzent; width: 2 }
                Absatz { font.weight: Font.DemiBold; text: "Dafür fehlt noch ein passender Browser" }
                Absatz { text: "Es geht mit Firefox, Chromium, Chrome, Brave, Vivaldi oder Edge. Hole dir einen davon im Programmladen." }
            }

            // ---- Schon angelegt
            Titel { visible: fenster.stand === "start" && D.seiten.length > 0; font.pixelSize: 16; text: "Deine Webseiten" }
            Karte {
                visible: fenster.stand === "start" && D.seiten.length > 0
                Repeater {
                    model: D.seiten
                    RowLayout {
                        required property var modelData
                        spacing: 12
                        Seitenbild { Layout.preferredWidth: 32; Layout.preferredHeight: 32; source: modelData.bild }
                        ColumnLayout {
                            spacing: 0
                            Absatz { text: modelData.name; font.weight: Font.DemiBold; wrapMode: Text.NoWrap; elide: Text.ElideRight }
                            Absatz { text: modelData.wo; color: F.neben; font.pixelSize: 12; wrapMode: Text.NoWrap; elide: Text.ElideRight }
                        }
                        Knopf { text: "Ändern"; Accessible.name: modelData.name + " ändern"; onClicked: D.aendere(modelData.id) }
                        Knopf { text: "Entfernen"; Accessible.name: modelData.name + " entfernen"; onClicked: D.frageWeg(modelData.id) }
                    }
                }
            }

            // ---- Nachsehen
            Titel { visible: fenster.stand === "suche"; font.pixelSize: 16; text: "Rastona holt Name und Bild der Seite …" }
            Rectangle {
                id: balken
                visible: fenster.stand === "suche"
                Layout.fillWidth: true
                implicitHeight: 8; radius: 4; color: Qt.alpha(F.text, .12); clip: true
                Rectangle {
                    property real lauf: 0
                    x: lauf * balken.width * .7
                    width: parent.width * .3; height: 8; radius: 4; color: F.akzent
                    SequentialAnimation on lauf {
                        running: balken.visible; loops: Animation.Infinite
                        NumberAnimation { from: 0; to: 1; duration: 900; easing.type: Easing.InOutQuad }
                        NumberAnimation { from: 1; to: 0; duration: 900; easing.type: Easing.InOutQuad }
                    }
                }
            }

            // ---- So wird es aussehen
            Titel { visible: fenster.stand === "frage"; text: w.id ? "Webseite ändern" : "So wird dein Programm aussehen" }
            Karte {
                visible: fenster.stand === "frage" && !w.da
                Absatz { text: "Die Seite antwortet gerade nicht. Stimmt die Adresse? Anlegen kannst du sie trotzdem." }
            }
            RowLayout {
                visible: fenster.stand === "frage"
                spacing: 18
                ColumnLayout {
                    Layout.alignment: Qt.AlignTop
                    spacing: 8
                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        implicitWidth: 84; implicitHeight: 84; radius: F.ecke; color: F.karte; border.color: F.linie
                        Seitenbild { visible: w.bild !== ""; anchors.centerIn: parent; width: 64; height: 64; source: w.bild }
                        Rectangle {
                            visible: w.bild === ""
                            anchors.centerIn: parent
                            width: 58; height: 58; radius: 12; color: F.akzent
                            T { anchors.centerIn: parent; text: (name.text.trim() || "W").charAt(0).toUpperCase(); font.pixelSize: 30; font.weight: Font.Bold; color: F.akzenttext }
                        }
                    }
                    Knopf { text: "Anderes Bild"; onClicked: D.waehleBild() }
                }
                ColumnLayout {
                    Layout.alignment: Qt.AlignTop
                    spacing: 6
                    T { text: "Name"; color: F.neben }
                    Feld { id: name; Layout.fillWidth: true; implicitHeight: 38; font.pixelSize: 15; maximumLength: 60; Accessible.name: "Name"; onAccepted: fenster.los() }
                    T { text: "Adresse"; color: F.neben; Layout.topMargin: 4 }
                    Feld { id: ort; Layout.fillWidth: true; Accessible.name: "Adresse"; onAccepted: fenster.los() }
                }
            }
            Wahl { id: leiste; visible: fenster.stand === "frage" && !w.id; text: "Gleich an die Leiste anheften"; onGeklickt: an = !an }
            Absatz {
                visible: fenster.stand === "frage" && fenster.gewaehlt.art !== ""
                color: F.neben
                text: fenster.gewaehlt.art === "fuchs" ? "Beim ersten Öffnen meldest du dich auf der Seite einmal neu an. Danach merkt sie sich das."
                    : fenster.getrennt ? "Diese Seite hat ihre eigene Anmeldung, getrennt vom Browser." : "Bist du auf der Seite in " + fenster.gewaehlt.name + " schon angemeldet, bleibt das so."
            }
            Karte {
                visible: fenster.stand === "frage" && D.erweitert && fenster.alleBrowser.length > 0
                T { text: "Für Experten"; color: F.neben }
                Absatz { text: "Welcher Browser zeigt die Seite?" }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: [{ id: "", name: "Der gewohnte" }].concat(fenster.alleBrowser)
                        Knopf { required property var modelData; text: modelData.name; betont: fenster.browser === modelData.id; onClicked: fenster.browser = modelData.id }
                    }
                }
                Wahl {
                    visible: fenster.gewaehlt.art === "chrom"
                    text: "Eigene Anmeldung"
                    hilfe: "Zum Beispiel für ein zweites Konto auf derselben Seite."
                    an: fenster.getrennt
                    onGeklickt: fenster.getrennt = !fenster.getrennt
                }
            }

            // ---- Fertig
            RowLayout {
                visible: fenster.stand === "fertig" || fenster.stand === "weg"
                spacing: 16
                Seitenbild { visible: source != ""; Layout.preferredWidth: 56; Layout.preferredHeight: 56; source: w.bild }
                Titel { text: fenster.stand === "weg" ? "„" + w.name + "“ entfernen?" : w.neu ? "„" + w.name + "“ ist jetzt ein Programm" : "Gespeichert" }
            }
            Absatz { visible: fenster.stand === "fertig" && w.neu === true; text: w.leiste ? "Du findest es in der Leiste und im Startmenü." : "Du findest es im Startmenü." }
            Absatz { visible: fenster.stand === "fertig" && w.neu === true; color: F.neben; text: "Ändern oder entfernen: Klicke es mit der rechten Maustaste an." }
            Absatz { visible: fenster.stand === "weg"; text: "Das Programm verschwindet aus Leiste und Startmenü. Die Webseite selbst bleibt, wie sie ist." + (w.profil ? " Deine Anmeldung auf der Seite kommt in den Papierkorb." : "") }
        }
    }

    // Unten rechts immer derselbe Platz für „weiter“
    Rectangle {
        id: fuss
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 62; color: F.karte
        Rectangle { width: parent.width; height: 1; color: F.linie }
        RowLayout {
            anchors { fill: parent; leftMargin: 20; rightMargin: 20 }
            spacing: 10
            Knopf { visible: fenster.stand === "fertig"; text: "Noch eine"; onClicked: D.zurueck() }
            Knopf { visible: fenster.stand === "frage" && w.id !== ""; text: "Entfernen"; onClicked: D.frageWeg(w.id) }
            Item { Layout.fillWidth: true }
            Knopf {
                text: fenster.stand === "start" || fenster.stand === "fertig" ? "Schließen" : "Zurück"
                onClicked: fenster.stand === "start" || fenster.stand === "fertig" ? fenster.close() : D.zurueck()
            }
            Knopf {
                id: weiter
                visible: fenster.stand !== "suche"
                enabled: fenster.stand !== "start" || adresse.text.trim() !== ""
                betont: true
                rot: fenster.stand === "weg"
                text: ({ start: "Weiter", frage: w.id ? "Speichern" : "Anlegen", fertig: "Öffnen", weg: "Entfernen" })[fenster.stand] || ""
                onClicked: fenster.los()
            }
        }
    }
}
