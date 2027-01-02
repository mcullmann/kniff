import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import "../dateien"

// Der Assistent für Windows-Programme. Immer nur ein Schritt, eine Frage und ein betonter Knopf.
Window {
    id: fenster
    readonly property var w: D.w
    readonly property string stand: w.stand
    readonly property bool beschaeftigt: stand === "holen" || stand === "vorbereiten" || stand === "mono"
    title: "Windows-Programme"
    width: 560
    minimumWidth: 460
    height: 380
    minimumHeight: 300
    // Wächst mit dem Inhalt, schrumpft aber nicht: Sonst spränge der Knopf unten bei jedem Schritt woandershin.
    readonly property int noetig: Math.min(Screen.desktopAvailableHeight - 60, inhalt.implicitHeight + fuss.height + 46)
    onNoetigChanged: if (noetig > height) height = noetig
    color: F.rahmen
    visible: stand !== "pruefe" && !(stand === "laeuft" && D.still_())
    onClosing: e => {
        if (beschaeftigt) { e.accepted = false; warte.visible = true; }
        else Qt.quit();
    }
    onStandChanged: {
        warte.visible = false;
        // Die Fenster der Installation gehen in der Mitte auf; die Anleitung daneben bleibt lesbar.
        if (stand === "laeuft" && w.einrichter && Screen.width > 1100)
            x = Screen.virtualX + 24;
    }
    Shortcut { sequence: "Esc"; onActivated: fenster.close() }

    component Absatz: T { Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 14; lineHeight: 1.15 }
    component Titel: Absatz { font.pixelSize: 20; font.weight: Font.DemiBold; lineHeight: 1 }
    component Schritt: RowLayout {
        id: sr
        property int nr
        property string text
        spacing: 12
        Rectangle {
            Layout.alignment: Qt.AlignTop
            implicitWidth: 26; implicitHeight: 26; radius: 13; color: F.akzent
            T { anchors.centerIn: parent; text: sr.nr; color: F.akzenttext; font.weight: Font.Bold }
        }
        Absatz { text: sr.text; Layout.alignment: Qt.AlignVCenter }
    }
    component Karte: Rectangle {
        default property alias kinder: innen.data
        Layout.fillWidth: true
        implicitHeight: innen.implicitHeight + 28
        radius: F.ecke; color: F.karte; border.color: F.linie
        ColumnLayout { id: innen; x: 16; y: 14; width: parent.width - 32; spacing: 10 }
    }
    component Laufbalken: Rectangle {
        id: lb
        property int prozent: -1
        Layout.fillWidth: true
        implicitHeight: 8; radius: 4; color: Qt.alpha(F.text, .12); clip: true
        Rectangle {
            visible: lb.prozent >= 0
            width: parent.width * Math.max(lb.prozent, 2) / 100; height: 8; radius: 4; color: F.akzent
            Behavior on width { NumberAnimation { duration: F.dauer * 1.6; easing.type: Easing.InOutQuad } }
        }
        Rectangle {
            visible: lb.prozent < 0
            property real lauf: 0
            x: lauf * lb.width * .7
            width: parent.width * .3; height: 8; radius: 4; color: F.akzent
            SequentialAnimation on lauf {
                running: lb.visible && lb.prozent < 0; loops: Animation.Infinite
                NumberAnimation { from: 0; to: 1; duration: 900; easing.type: Easing.InOutQuad }
                NumberAnimation { from: 1; to: 0; duration: 900; easing.type: Easing.InOutQuad }
            }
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
            spacing: 12

            // Kopf: Bild und Name des Programms
            RowLayout {
                visible: fenster.stand !== "start"
                spacing: 16
                Image {
                    Layout.preferredWidth: 56; Layout.preferredHeight: 56
                    source: w.bild || "image://datei/blatt/programm/" + (w.datei.toLowerCase().endsWith(".msi") ? "MSI" : "EXE")
                    sourceSize: w.bild ? undefined : Qt.size(56, 56)
                    fillMode: Image.PreserveAspectFit; smooth: true; mipmap: true
                }
                ColumnLayout {
                    spacing: 2
                    Titel { text: w.name; maximumLineCount: 2; elide: Text.ElideRight }
                    Absatz { visible: text !== ""; font.pixelSize: 13; color: F.neben; text: w.hersteller ? "Laut Datei von: " + w.hersteller : fenster.stand === "frage" ? "Wer es gemacht hat, steht nicht in der Datei." : "" }
                }
            }

            // ---- Startseite: die Anleitung
            Titel { visible: fenster.stand === "start"; text: "Windows-Programme öffnen" }
            Absatz { visible: fenster.stand === "start"; text: "Programme für Windows erkennst du an der Endung .exe oder .msi. Viele davon laufen auch hier. So geht es:" }
            Karte {
                visible: fenster.stand === "start"
                Schritt { nr: 1; text: "Sieh zuerst im Startmenü und im Programmladen nach. Gibt es das Programm für Linux, läuft es besser." }
                Schritt { nr: 2; text: "Sonst lade die Datei von der echten Seite des Herstellers herunter." }
                Schritt { nr: 3; text: "Klicke sie doppelt an. Rastona führt dich dann durch alles Weitere." }
            }
            Absatz { visible: fenster.stand === "start" && w.bereit && !w.leer; color: F.neben; text: "Fertig eingerichtete Programme stehen im Startmenü." }
            RowLayout {
                visible: fenster.stand === "start" && w.bereit && !w.leer
                spacing: 10
                Knopf { text: "Programme entfernen"; onClicked: D.werkzeug("uninstaller") }
                Knopf { visible: D.erweitert; text: "Wine einstellen"; onClicked: D.werkzeug("winecfg") }
            }

            // ---- Es gibt etwas Besseres
            Karte {
                visible: !!w.linux && (fenster.stand === "frage" || fenster.stand === "geht_nicht" && w.text !== w.linux.text)
                border { color: F.akzent; width: 2 }
                RowLayout {
                    spacing: 10
                    Z { zeichen: "stern"; farbe: F.akzentwort; width: 22; height: 22; Layout.alignment: Qt.AlignTop }
                    Absatz { font.weight: Font.DemiBold; text: w.linux ? w.linux.text : "" }
                }
                Knopf {
                    visible: !!w.linux && (w.linux.da || w.linux.ziel) !== ""
                    betont: true
                    text: !w.linux ? "" : w.linux.da ? w.linux.name + " öffnen" : w.linux.name + (w.linux.web ? " im Internet öffnen" : " für Linux holen")
                    onClicked: w.linux.da ? D.oeffneProgramm(w.linux.da) : D.adresse(w.linux.ziel)
                }
            }

            // ---- Frage
            Karte {
                visible: fenster.stand === "frage"
                Absatz { font.weight: Font.DemiBold; text: "Kommt die Datei von einer Seite, der du vertraust?" }
                Absatz { color: F.neben; text: "Ein Windows-Programm darf alle deine Dateien lesen und ändern. Bist du unsicher, frag jemanden, der sich auskennt." }
            }
            Karte {
                visible: fenster.stand === "frage" && !(w.bereit && !w.leer)
                Absatz { font.weight: Font.DemiBold; text: "Beim ersten Mal dauert es ein paar Minuten" }
                Schritt { visible: !w.bereit; nr: 1; text: "Rastona holt „Wine“ aus dem Internet, etwa 1 GB. Wine übersetzt Windows-Programme für Linux. Dafür brauchst du das Passwort des Rechners." }
                Schritt { nr: w.bereit ? 1 : 2; text: "Rastona legt einen eigenen Platz für Windows-Programme an." }
                Schritt { nr: w.bereit ? 2 : 3; text: w.einrichter ? "Dann öffnet sich die Installation." : "Dann startet das Programm." }
            }
            RowLayout {
                visible: fenster.stand === "frage" && !w.einrichter
                spacing: 10
                Schalter { id: merken; an: true; onGeklickt: an = !an }
                Absatz { text: "Beim nächsten Doppelklick sofort starten" ; MouseArea { anchors.fill: parent; onClicked: merken.an = !merken.an } }
            }

            // ---- Holen und vorbereiten
            Titel { visible: fenster.beschaeftigt && fenster.stand !== "mono"; font.pixelSize: 16; text: fenster.stand === "holen" ? "Schritt 1 von 3: Wine wird geholt …" : "Schritt 2 von 3: Der Platz für Windows-Programme entsteht …" }
            Laufbalken { visible: fenster.beschaeftigt && fenster.stand !== "mono"; prozent: fenster.stand === "holen" ? w.fortschritt : -1 }
            Absatz { visible: fenster.beschaeftigt && fenster.stand !== "mono"; color: F.neben; text: fenster.stand === "holen" ? (w.zeile === "" ? "Gleich fragt ein Fenster nach dem Passwort." : "Das dauert ein paar Minuten. Du kannst zusehen oder etwas anderes tun.") : "Das dauert ungefähr eine Minute und passiert nur einmal." }
            Absatz { visible: fenster.stand === "holen" && D.erweitert && text !== ""; color: F.neben; font.pixelSize: 13; font.family: "monospace"; wrapMode: Text.NoWrap; elide: Text.ElideRight; text: w.zeile }
            Absatz { id: warte; visible: false; font.weight: Font.DemiBold; text: "Bitte lass das Fenster noch offen, bis dieser Schritt fertig ist." }

            // ---- Läuft
            Titel { visible: fenster.stand === "laeuft"; font.pixelSize: 16; text: w.einrichter ? "Jetzt öffnet sich die Installation" : "Das Programm startet …" }
            Karte {
                visible: fenster.stand === "laeuft" && w.einrichter
                Schritt { nr: 1; text: "Such dir eine Sprache aus, wenn du gefragt wirst, und klicke auf „OK“." }
                Schritt { nr: 2; text: "Klicke auf „Weiter“ oder „Next“, bis es losgeht. Die Vorschläge passen fast immer." }
                Schritt { nr: 3; text: "Lies genau, was angekreuzt ist. Zusätzliche Programme brauchst du nicht." }
                Schritt { nr: 4; text: "Klicke am Ende auf „Fertig“, „Finish“ oder „Close“. Dann geht es hier weiter." }
            }
            Laufbalken { visible: fenster.stand === "laeuft" }

            // ---- Zusatz für .NET
            Titel { visible: fenster.stand === "mono"; font.pixelSize: 16; text: "Noch ein Baustein: „Mono“ wird geholt …" }
            Absatz { visible: fenster.stand === "mono"; text: "Dieses Programm braucht ihn. Das dauert einen Moment und ist nur einmal nötig. Danach startet es von selbst." }
            Laufbalken { visible: fenster.stand === "mono"; prozent: w.fortschritt }

            // ---- Fertig
            Titel { visible: fenster.stand === "fertig"; font.pixelSize: 16; text: w.programme.length ? "Fertig! Du findest es ab jetzt im Startmenü." : "Die Installation ist zu Ende." }
            Absatz { visible: fenster.stand === "fertig" && !w.programme.length; text: "Im Startmenü ist nichts Neues dazugekommen. Manche Programme tragen sich dort nicht ein." }
            Karte {
                visible: fenster.stand === "fertig" && w.programme.length > 0
                Repeater {
                    model: w.programme.slice(0, 4)
                    RowLayout {
                        required property var modelData
                        required property int index
                        Absatz { text: modelData.name; font.weight: Font.DemiBold; wrapMode: Text.NoWrap; elide: Text.ElideRight }
                        Knopf { text: "Starten"; betont: index === 0; focus: index === 0 && fenster.stand === "fertig"; onClicked: D.oeffne(modelData.datei) }
                    }
                }
            }

            // ---- Geht nicht
            Titel { visible: fenster.stand === "fehler"; font.pixelSize: 16; text: "Das hat nicht geklappt" }
            Titel { visible: fenster.stand === "geht_nicht"; font.pixelSize: 16; text: "Das geht hier nicht" }
            Absatz { visible: fenster.stand === "fehler" || fenster.stand === "geht_nicht"; text: w.text }
            Knopf {
                visible: fenster.stand === "geht_nicht" && !!w.linux && w.text === w.linux.text && w.linux.ziel !== ""
                betont: true
                text: visible ? w.linux.name + " im Internet öffnen" : ""
                onClicked: D.adresse(w.linux.ziel)
            }
            Karte {
                visible: fenster.stand === "fehler" && w.befehl !== ""
                RowLayout {
                    Absatz { text: w.befehl; font.family: "monospace"; font.pixelSize: 13; wrapMode: Text.WrapAnywhere }
                    Knopf { text: "Kopieren"; onClicked: { D.kopiere(w.befehl); text = "Kopiert"; } }
                }
            }
            Karte {
                visible: fenster.stand === "fehler" && w.befehl === ""
                Absatz { font.weight: Font.DemiBold; text: "Das kannst du versuchen:" }
                Schritt { nr: 1; text: "Suche im Programmladen nach einem ähnlichen Programm für Linux." }
                Schritt { nr: 2; text: "Schau in der Liste von Wine nach, ob das Programm überhaupt läuft." }
                Schritt { nr: 3; text: "Probiere „Bottles“. Es bringt für viele Programme fertige Einstellungen mit." }
                RowLayout {
                    spacing: 8
                    Knopf { text: "Liste von Wine"; onClicked: D.adresse("winedb") }
                    Knopf { text: "Bottles ansehen"; onClicked: D.adresse("bottles") }
                    Knopf { visible: D.erweitert; text: "Protokoll"; onClicked: D.zeigeProtokoll() }
                }
            }
            Absatz { visible: !fenster.beschaeftigt && text !== ""; color: F.akzentwort; text: w.zeile }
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
            Knopf { visible: fenster.stand === "start" && !w.bereit; text: "Wine schon jetzt holen"; onClicked: D.los(false) }
            Item { Layout.fillWidth: true }
            Knopf { visible: !fenster.beschaeftigt; text: fenster.stand === "frage" ? "Abbrechen" : "Schließen"; onClicked: fenster.close() }
            Knopf { visible: fenster.stand === "start"; betont: true; focus: visible; text: "Datei aussuchen"; onClicked: D.waehle() }
            Knopf {
                visible: fenster.stand === "frage" || fenster.stand === "fehler"
                betont: fenster.stand === "fehler" || !w.linux
                text: fenster.stand === "fehler" ? "Noch einmal" : w.linux ? "Trotzdem öffnen" : !w.bereit || w.leer ? "Los geht’s" : w.einrichter ? "Installieren" : "Starten"
                onClicked: D.los(!w.einrichter && merken.an)
            }
        }
    }
}
