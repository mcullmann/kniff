import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import "../dateien"

// Fehlersuche: erst fragen, was nicht klappt, dann von selbst nachsehen. Oben steht immer der wahrscheinlichste Grund.
Window {
    id: fenster
    readonly property var w: D.w
    readonly property var themen: JSON.parse(D.themen)
    readonly property bool start: w.thema === ""
    readonly property var schlechte: w.ergebnisse.map((e, i) => Object.assign({ nr: i }, e)).filter(e => e.stand !== "gut")
    readonly property var gute: w.ergebnisse.filter(e => e.stand === "gut")
    readonly property bool testbar: w.thema === "handy" && w.variante === "teilen"
    property bool experte: D.erweitert
    title: "Fehlersuche"
    width: 720
    minimumWidth: 560
    height: 660
    minimumHeight: 420
    color: F.rahmen
    visible: true
    onClosing: Qt.quit()
    onStartChanged: roller.contentY = 0

    Shortcut { sequence: "Esc"; onActivated: fenster.start ? fenster.close() : D.waehle("", "") }
    Shortcut { sequence: "Alt+Left"; enabled: !fenster.start; onActivated: D.waehle("", "") }
    Shortcut { sequence: "F5"; onActivated: D.pruefe() }

    component Absatz: T { Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 14; lineHeight: 1.15 }
    component Neben: Absatz { color: F.neben; font.pixelSize: 13 }
    component Titel: Absatz { font.pixelSize: 20; font.weight: Font.DemiBold; lineHeight: 1 }
    component Fett: Absatz { font.pixelSize: 16; font.weight: Font.DemiBold; lineHeight: 1 }
    component Karte: Rectangle {
        default property alias kinder: innen.data
        property color rand: F.linie
        Layout.fillWidth: true
        implicitHeight: innen.implicitHeight + 28
        radius: F.ecke; color: F.karte
        border { color: rand; width: Qt.colorEqual(rand, F.linie) ? 1 : 2 }
        ColumnLayout { id: innen; x: 16; y: 14; width: parent.width - 32; spacing: 10 }
    }
    component Marke: Rectangle {
        property string stand
        implicitWidth: 28; implicitHeight: 28; radius: 14
        color: stand === "gut" ? "#1d8a55" : stand === "schlecht" ? "#c42b1c" : stand === "achtung" ? "#b35c00" : F.neben
        Z { visible: parent.stand === "gut" || parent.stand === "schlecht"; anchors.centerIn: parent; zeichen: parent.stand === "gut" ? "haken" : "zu"; farbe: "white"; strich: 2.4 }
        T { visible: parent.stand === "achtung" || parent.stand === "info"; anchors.centerIn: parent; text: parent.stand === "info" ? "i" : "!"; color: parent.stand === "info" ? F.karte : "white"; font.pixelSize: 17; font.weight: Font.Bold }
    }
    // Ein Ergebnis: was los ist, was hilft, Knopf
    component Ergebnis: Karte {
        id: ergebnis
        property var e
        signal hilf()
        rand: !e || !e.stand ? F.linie : e.stand === "schlecht" ? "#c42b1c" : e.stand === "achtung" ? "#b35c00" : e.stand === "gut" ? "#1d8a55" : F.linie
        RowLayout {
            spacing: 14
            Marke { Layout.alignment: Qt.AlignTop; stand: ergebnis.e?.stand ?? "" }
            ColumnLayout {
                spacing: 8
                Fett { Layout.topMargin: 5; text: ergebnis.e?.name ?? "" }
                Absatz { visible: text !== ""; text: ergebnis.e?.text ?? "" }
                Repeater {
                    model: ergebnis.e?.schritte ?? []
                    RowLayout {
                        required property string modelData
                        required property int index
                        spacing: 8
                        T { Layout.alignment: Qt.AlignTop; text: (ergebnis.e?.schritte.length ?? 0) > 1 ? (index + 1) + "." : "→"; font.pixelSize: 14; font.weight: Font.DemiBold; color: F.akzentwort }
                        Absatz { text: modelData }
                    }
                }
                RowLayout {
                    visible: (ergebnis.e?.befehl ?? "") !== ""
                    spacing: 10
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: befehl.implicitHeight + 16
                        radius: F.klein; color: F.hauch
                        T { id: befehl; x: 10; y: 8; width: parent.width - 20; text: ergebnis.e?.befehl ?? ""; font.family: "monospace"; wrapMode: Text.WrapAnywhere; elide: Text.ElideNone }
                    }
                    Knopf { text: "Kopieren"; onClicked: D.kopiere(ergebnis.e.befehl) }
                }
                Knopf { visible: !!ergebnis.e?.tun; text: ergebnis.e?.tun?.name ?? ""; betont: ergebnis.e?.stand === "schlecht"; onClicked: ergebnis.hilf() }
            }
        }
    }

    Flickable {
        id: roller
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: fuss.top }
        contentHeight: inhalt.implicitHeight + 44
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ColumnLayout {
            id: inhalt
            x: 24; y: 22
            width: parent.width - 48
            spacing: 14

            // ==================================================== Übersicht
            Titel { visible: fenster.start; text: "Was klappt nicht?" }
            Neben { visible: fenster.start; text: "Rastona sieht dann nach, woran es liegt. Dabei ändert es nichts." }
            GridLayout {
                visible: fenster.start
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 12; rowSpacing: 12
                Repeater {
                    model: fenster.themen
                    Rectangle {
                        id: feld
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: 10
                        implicitHeight: Math.max(68, zeilen.implicitHeight + 24)
                        radius: F.ecke
                        color: maus.containsMouse ? F.kartenhauch : F.karte
                        border { color: activeFocus ? F.text : F.linie; width: activeFocus ? 2 : 1 }
                        activeFocusOnTab: true
                        focus: index === 0
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.name + ": " + modelData.frage
                        Accessible.onPressAction: D.waehle(modelData.id, "")
                        Keys.onReturnPressed: D.waehle(modelData.id, "")
                        Keys.onSpacePressed: D.waehle(modelData.id, "")
                        MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: D.waehle(feld.modelData.id, "") }
                        Z { x: 16; width: 26; height: 26; anchors.verticalCenter: parent.verticalCenter; zeichen: feld.modelData.zeichen; farbe: F.akzentwort }
                        Column {
                            id: zeilen
                            anchors { left: parent.left; leftMargin: 58; right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                            spacing: 2
                            T { width: parent.width; text: feld.modelData.name; font.pixelSize: 15; font.weight: Font.DemiBold }
                            T { width: parent.width; text: feld.modelData.frage; color: F.neben; wrapMode: Text.Wrap; elide: Text.ElideNone }
                        }
                    }
                }
            }
            Karte {
                visible: fenster.start
                T { text: "Welche Anschlüsse braucht Rastona im Netz?"; font.pixelSize: 14; color: F.akzentwort
                    Accessible.role: Accessible.Button; Accessible.name: text; Accessible.onPressAction: fenster.experte = !fenster.experte
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: fenster.experte = !fenster.experte } }
                Neben { visible: fenster.experte; text: "Für Router und Firewall. Herein hört nur „Handy“ zu. Aus dem Internet braucht Rastona nirgends eine Freigabe." }
                Repeater {
                    model: fenster.experte && fenster.start ? JSON.parse(D.ports) : []
                    RowLayout {
                        required property var modelData
                        spacing: 12
                        Layout.fillWidth: true
                        T { Layout.preferredWidth: 130; Layout.alignment: Qt.AlignTop; text: modelData.name; font.weight: Font.DemiBold }
                        ColumnLayout {
                            spacing: 1
                            Absatz { text: modelData.was + ", " + modelData.richtung; font.family: "monospace"; font.pixelSize: 13 }
                            Neben { text: modelData.text }
                        }
                    }
                }
                Knopf { visible: fenster.experte; text: "Liste kopieren"; onClicked: D.kopierePorts() }
            }

            // ==================================================== Ein Thema
            Titel { visible: !fenster.start; text: w.name }
            Neben { visible: !fenster.start && !w.varianten.length; text: w.frage }
            Flow {
                visible: w.varianten.length > 0
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: w.varianten
                    Knopf { required property var modelData; text: modelData.name; betont: modelData.id === w.variante; onClicked: D.waehle(w.thema, modelData.id) }
                }
            }
            RowLayout {
                visible: w.feld !== ""
                spacing: 10
                Feld { id: eingabe; Layout.fillWidth: true; placeholderText: w.feld; Accessible.name: w.feld; onAccepted: D.frage(text)
                    Connections { target: D; function onGeaendert() { if (w.eingabe === "" && fenster.start) eingabe.text = ""; } } }
                Knopf { text: "Prüfen"; onClicked: D.frage(eingabe.text) }
            }
            Karte { visible: w.zeile !== ""; Absatz { text: w.zeile; font.weight: Font.DemiBold; color: F.akzentwort } }
            Fett { visible: !fenster.start && !(w.test.name && fenster.schlechte.length === 0); text: w.laeuft ? "Rastona sieht nach …" : w.urteil }
            Repeater {
                model: fenster.start || w.laeuft ? [] : fenster.schlechte
                Ergebnis { required property var modelData; e: modelData; onHilf: D.hilf(modelData.nr) }
            }

            // ---- Test mit dem Handy selbst
            Karte {
                visible: fenster.testbar
                rand: w.code !== "" ? F.akzent : F.linie
                Fett { text: "Mit dem Handy ausprobieren" }
                Absatz { visible: w.code === ""; text: "Rastona zeigt einen Code und passt auf, wie weit dein Handy kommt. So findet es den Grund am genauesten." }
                Knopf { visible: w.code === ""; text: "Test starten"; betont: true; onClicked: D.teste() }
                RowLayout {
                    visible: w.code !== ""
                    spacing: 18
                    Rectangle {
                        Layout.alignment: Qt.AlignTop
                        implicitWidth: 200; implicitHeight: 200; radius: 10; color: "white"; border.color: F.linie
                        Accessible.role: Accessible.Graphic
                        Accessible.name: "QR-Code für die Kamera des Handys"
                        Image { anchors.fill: parent; anchors.margins: 4; source: w.code; sourceSize: Qt.size(400, 400); smooth: false; fillMode: Image.PreserveAspectFit }
                    }
                    ColumnLayout {
                        Layout.alignment: Qt.AlignTop
                        spacing: 10
                        Absatz { text: "1. Öffne am Handy die Kamera." }
                        Absatz { text: "2. Halte sie auf den Code und tippe auf den Link." }
                        Absatz { text: "3. Warte kurz. Rastona merkt von selbst, ob es klappt." }
                        Row {
                            spacing: 10
                            Knopf { visible: !w.fertig; text: "Die Seite geht nicht auf"; onClicked: D.werte() }
                            Knopf { text: "Test beenden"; onClicked: D.halteTest() }
                        }
                    }
                }
            }
            Ergebnis { visible: fenster.testbar && !!w.test.name; e: w.test }
            Karte {
                visible: fenster.testbar && !w.fertig
                Fett { text: "Wo steckt das Handy?" }
                Absatz { text: "Kennt Rastona seine Adresse, kann es genauer nachsehen. Am iPhone: „Einstellungen“, „WLAN“, ⓘ neben deinem WLAN. Bei Android: „Einstellungen“, „WLAN“, dein WLAN antippen." }
                RowLayout {
                    spacing: 10
                    Feld { id: adresse; Layout.fillWidth: true; placeholderText: "IP-Adresse, vier Zahlen mit Punkten"; Accessible.name: "IP-Adresse des Handys"; onAccepted: D.sucheHandy(text) }
                    Knopf { text: "Nachsehen"; onClicked: D.sucheHandy(adresse.text) }
                }
            }
            Ergebnis { visible: fenster.testbar && !!w.handy.name; e: w.handy }

            Karte {
                visible: !fenster.start && !w.laeuft && w.selbst.length > 0
                Fett { text: "Das kannst nur du sehen" }
                Repeater {
                    model: w.selbst
                    RowLayout {
                        required property string modelData
                        spacing: 10
                        Z { Layout.alignment: Qt.AlignTop; Layout.preferredWidth: 18; Layout.preferredHeight: 18; zeichen: "auge"; farbe: F.neben }
                        Absatz { text: modelData }
                    }
                }
            }
            Karte {
                visible: !fenster.start && !w.laeuft && fenster.gute.length > 0
                Fett { text: "Das ist in Ordnung" }
                Repeater {
                    model: fenster.gute
                    RowLayout {
                        required property var modelData
                        spacing: 10
                        Z { Layout.alignment: Qt.AlignTop; Layout.preferredWidth: 18; Layout.preferredHeight: 18; zeichen: "haken"; farbe: "#22b573"; strich: 2.4 }
                        Absatz { text: modelData.name }
                    }
                }
            }
            Karte {
                visible: !fenster.start && w.angaben.length > 0
                T { text: "Angaben für Experten"; font.pixelSize: 14; color: F.akzentwort
                    Accessible.role: Accessible.Button; Accessible.name: text; Accessible.onPressAction: fenster.experte = !fenster.experte
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: fenster.experte = !fenster.experte } }
                Repeater {
                    model: fenster.experte ? w.angaben : []
                    ColumnLayout {
                        required property var modelData
                        spacing: 1
                        Neben { text: modelData.name }
                        Absatz { text: modelData.wert; font.pixelSize: 13 }
                    }
                }
                Knopf { visible: fenster.experte; text: "Angaben kopieren"; onClicked: D.kopiereAngaben() }
            }
        }
    }

    // Unten rechts immer derselbe Platz
    Rectangle {
        id: fuss
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 62; color: F.karte
        Rectangle { width: parent.width; height: 1; color: F.linie }
        RowLayout {
            anchors { fill: parent; leftMargin: 20; rightMargin: 20 }
            Item { Layout.fillWidth: true }
            Knopf { visible: !fenster.start; text: "Noch einmal prüfen"; enabled: !w.laeuft; onClicked: D.pruefe() }
            Knopf { visible: !fenster.start; text: "Zurück"; onClicked: D.waehle("", "") }
            Knopf { text: "Schließen"; onClicked: fenster.close() }
        }
    }
}
