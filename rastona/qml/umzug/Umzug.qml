import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import QtQuick.Controls.Basic
import "../dateien"

// Der Umzugshelfer. Immer nur ein Schritt, eine Frage und ein betonter Knopf.
Window {
    id: fenster
    readonly property var w: D.w
    readonly property string stand: w.stand
    readonly property var punkte: JSON.parse(D.punkte)
    title: "Umzug von Windows"
    width: 600
    minimumWidth: 480
    height: 480
    minimumHeight: 320
    // Wächst mit dem Inhalt, schrumpft aber nicht: Sonst spränge der Knopf unten bei jedem Schritt woandershin.
    readonly property int noetig: Math.min(Screen.desktopAvailableHeight - 60, inhalt.implicitHeight + fuss.height + 46)
    onNoetigChanged: if (noetig > height) height = noetig
    color: F.rahmen
    visible: true
    onClosing: e => {
        if (stand === "laeuft") { e.accepted = false; sicher.visible = true; }
        else Qt.quit();
    }
    onStandChanged: {
        sicher.visible = false;
        blatt.contentY = 0;
        if (stand === "schluessel") { schluessel.text = ""; schluessel.forceActiveFocus(); }
        else if (stand !== "platten" && stand !== "wer") weiter.forceActiveFocus();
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
    component Wahlkarte: Rectangle {
        id: wk
        property string zeichen
        property string name
        property string text
        property string rechts
        property bool erste: false
        signal gewaehlt()
        Component.onCompleted: if (erste) forceActiveFocus()     // Eingabe nimmt die erste Karte statt eines Knopfs unten
        Layout.fillWidth: true
        implicitHeight: Math.max(62, spalte.implicitHeight + 24)
        radius: F.ecke; color: maus.containsMouse || activeFocus ? F.kartenhauch : F.karte
        border { color: activeFocus ? F.akzent : F.linie; width: activeFocus ? 2 : 1 }
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: name
        Keys.onReturnPressed: gewaehlt()
        Keys.onEnterPressed: gewaehlt()
        Keys.onSpacePressed: gewaehlt()
        RowLayout {
            anchors { fill: parent; leftMargin: 16; rightMargin: 16 }
            spacing: 12
            Z { zeichen: wk.zeichen; farbe: F.akzentwort; width: 26; height: 26 }
            ColumnLayout {
                id: spalte
                spacing: 2
                Absatz { text: wk.name; font.weight: Font.DemiBold }
                Absatz { visible: text !== ""; text: wk.text; color: F.neben; font.pixelSize: 13 }
            }
            T { visible: text !== ""; text: wk.rechts; color: F.neben }
        }
        MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: wk.gewaehlt() }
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
    component Wahl: Item {
        id: wahl
        property bool an
        property string text
        property string hilfe
        property string rechts
        signal geklickt()
        Layout.fillWidth: true
        implicitHeight: Math.max(30, worte.implicitHeight + 6)
        activeFocusOnTab: true
        Accessible.role: Accessible.CheckBox
        Accessible.name: text
        Accessible.checked: an
        Keys.onSpacePressed: geklickt()
        Rectangle { anchors { fill: parent; leftMargin: -8; rightMargin: -8 } radius: F.klein; color: "transparent"; border { width: wahl.activeFocus ? 2 : 0; color: F.akzent } }
        Rectangle {
            id: kasten
            anchors.verticalCenter: parent.verticalCenter
            width: 20; height: 20; radius: 4
            color: wahl.an ? F.akzent : "transparent"; border.color: wahl.an ? F.akzent : F.neben
            Z { visible: wahl.an; anchors.centerIn: parent; width: 14; height: 14; zeichen: "haken"; farbe: F.akzenttext; strich: 2.6 }
        }
        Column {
            id: worte
            anchors { left: kasten.right; leftMargin: 12; right: masse.left; rightMargin: 10; verticalCenter: parent.verticalCenter }
            T { width: parent.width; text: wahl.text; font.pixelSize: 14 }
            T { width: parent.width; visible: text !== ""; text: wahl.hilfe; color: F.neben; font.pixelSize: 13; wrapMode: Text.Wrap }
        }
        T { id: masse; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: wahl.rechts; color: F.neben; font.pixelSize: 13 }
        MouseArea { anchors.fill: parent; onClicked: wahl.geklickt() }
    }

    Flickable {
        id: blatt
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: fuss.top }
        contentHeight: inhalt.implicitHeight + 44
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Rollbalken {}
        ColumnLayout {
            id: inhalt
            x: 24; y: 22
            width: parent.width - 48
            spacing: 12

            // ---- Welche Platte?
            Titel { visible: fenster.stand === "platten"; text: "Dateien von Windows holen" }
            Absatz { visible: fenster.stand === "platten"; text: "Rastona kopiert deine Dateien und Lesezeichen hierher. Auf der Windows-Platte wird nichts verändert oder gelöscht." }
            Laufbalken { visible: fenster.stand === "platten" && w.sucht }
            Absatz { visible: fenster.stand === "platten" && w.platten.length > 0; font.weight: Font.DemiBold; text: w.platten.length > 1 ? "Auf welcher Platte liegt dein Windows? Meistens ist es die größte." : "Diese Platte hat Rastona gefunden. Klicke sie an." }
            Repeater {
                model: fenster.stand === "platten" ? w.platten : []
                Wahlkarte {
                    required property var modelData
                    required property int index
                    erste: index === 0
                    zeichen: modelData.zu ? "schloss" : modelData.aussen ? "stick" : "platte"
                    name: modelData.name
                    text: [modelData.zu ? "Verschlossen mit BitLocker" : "", modelData.platte, D.erweitert ? modelData.geraet : ""].filter(t => t).join(" · ")
                    rechts: modelData.masse
                    onGewaehlt: D.nimmPlatte(modelData.id)
                }
            }
            Karte {
                visible: fenster.stand === "platten" && !w.sucht && !w.platten.length
                Absatz { font.weight: Font.DemiBold; text: w.text || "Rastona findet noch keine Windows-Platte" }
                Schritt { nr: 1; text: "Stecke die Platte aus dem alten Rechner an. Dafür gibt es Kabel und Gehäuse mit USB." }
                Schritt { nr: 2; text: "Warte einen Moment. Sie erscheint hier von selbst." }
                Schritt { nr: 3; text: "Hast du deine Dateien schon auf einen Stick kopiert? Dann klicke unten auf „Ordner aussuchen“." }
            }

            // ---- BitLocker
            Titel { visible: fenster.stand === "schluessel"; text: "Diese Platte ist verschlossen" }
            Absatz { visible: fenster.stand === "schluessel"; text: "Windows hat sie mit BitLocker gesichert. Zum Öffnen brauchst du den Wiederherstellungsschlüssel. Das sind 48 Ziffern. Dein Windows-Passwort und deine PIN gehen hier nicht." }
            Karte {
                visible: fenster.stand === "schluessel"
                Absatz { font.weight: Font.DemiBold; text: "So findest du den Schlüssel" }
                Schritt { nr: 1; text: "Öffne am Handy oder hier die Seite aka.ms/myrecoverykey" }
                Schritt { nr: 2; text: "Melde dich mit dem Microsoft-Konto an, das du unter Windows benutzt hast." }
                Schritt { nr: 3; text: "Tippe die 48 Ziffern ab. Striche und Leerzeichen sind egal." }
                Absatz { color: F.neben; font.pixelSize: 13; text: "Manche haben den Schlüssel ausgedruckt oder auf einem Stick gespeichert. Bei einem Rechner aus der Schule oder Firma hat ihn die Technik dort." }
            }
            Feld {
                id: schluessel
                visible: fenster.stand === "schluessel"
                Layout.fillWidth: true
                implicitHeight: 40
                font.family: "monospace"
                placeholderText: "123456-123456-123456-…"
                inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                Accessible.name: "Wiederherstellungsschlüssel"
                onAccepted: D.schluessel(text)
            }
            Absatz { visible: fenster.stand === "schluessel"; color: F.neben; font.pixelSize: 13; text: "Rastona merkt sich den Schlüssel nicht." }

            // ---- Öffnen
            Titel { visible: fenster.stand === "oeffnen"; text: "Rastona sieht nach, was da ist …" }
            Laufbalken { visible: fenster.stand === "oeffnen" }
            Absatz { visible: fenster.stand === "oeffnen"; color: F.neben; text: "Fragt ein Fenster nach dem Passwort, ist das von diesem Rechner gemeint, nicht das von Windows." }

            // ---- Wer?
            Titel { visible: fenster.stand === "wer"; text: "Wessen Dateien möchtest du holen?" }
            Repeater {
                model: fenster.stand === "wer" ? w.konten : []
                Wahlkarte {
                    required property var modelData
                    required property int index
                    erste: index === 0
                    zeichen: "person"
                    name: modelData.name
                    text: modelData.alt ? "Von einem älteren Windows auf derselben Platte" : ""
                    onGewaehlt: D.nimmKonto(index)
                }
            }

            // ---- Was?
            Titel { visible: fenster.stand === "auswahl"; text: "Was soll mitkommen?" }
            Absatz { visible: fenster.stand === "auswahl"; color: F.neben; text: "Am besten lässt du alles angekreuzt." }
            Karte {
                visible: fenster.stand === "auswahl" && fenster.punkte.length > 0
                Repeater {
                    model: fenster.punkte.length
                    Wahl {
                        required property int index
                        readonly property var p: fenster.punkte[index] || ({ name: "", wohin: "", masse: "", hinweis: "", an: false, id: "" })
                        an: p.an
                        text: p.name
                        hilfe: [D.erweitert ? p.wohin : "", p.hinweis].filter(t => t).join(" · ")
                        rechts: p.masse || "zählt …"
                        onGeklickt: D.schalte(p.id)
                    }
                }
            }
            Karte {
                visible: fenster.stand === "auswahl" && (w.marken > 0 || w.markenDefekt !== "")
                Wahl {
                    visible: w.marken > 0
                    an: w.markenAn
                    text: w.marken === 1 ? "Ein Lesezeichen" : w.marken + " Lesezeichen"
                    hilfe: "Aus " + w.markenAus
                    onGeklickt: D.stelle("markenAn", !w.markenAn)
                }
                Absatz { visible: w.marken > 0 && w.markenAn && w.browser.length > 1; text: "In welchen Browser?"; color: F.neben; font.pixelSize: 13 }
                Flow {
                    visible: w.marken > 0 && w.markenAn && w.browser.length > 1
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: w.browser
                        Knopf { required property var modelData; text: modelData.name; betont: modelData.id === w.ziel; onClicked: D.stelle("ziel", modelData.id) }
                    }
                }
                Absatz { visible: w.markenDefekt !== ""; color: F.neben; font.pixelSize: 13; text: "Nicht lesbar: Lesezeichen aus " + w.markenDefekt }
            }
            Repeater {
                model: fenster.stand === "auswahl" ? w.fremd : []
                Absatz { required property var modelData; color: F.neben; text: "„" + modelData.name + "“ lag bei Windows " + modelData.wo + ". Das kommt nicht mit. Hole es danach von dort." }
            }
            Karte {
                visible: fenster.stand === "auswahl" && D.erweitert
                Absatz { font.weight: Font.DemiBold; text: "Für Experten" }
                Wahl { an: w.eigener; text: "Alles in den Ordner „Von Windows“ legen"; hilfe: "Statt in Dokumente, Bilder und so weiter"; onGeklickt: D.stelle("eigener", !w.eigener) }
                Wahl { an: w.kram; text: "Auch Verknüpfungen und Hilfsdateien"; hilfe: "*.lnk, desktop.ini, Thumbs.db, ~$…"; onGeklickt: D.stelle("kram", !w.kram) }
            }
            Absatz {
                visible: fenster.stand === "auswahl"
                font.weight: Font.DemiBold
                color: w.fehlt ? "#c42b1c" : F.text
                text: w.fehlt ? "Dafür fehlen " + w.fehlt + " Platz. Nimm etwas aus der Auswahl." : (w.misst ? "Bis jetzt " : "Zusammen ") + w.summe + ", frei sind " + w.frei + "."
            }

            // ---- Läuft
            Titel { visible: fenster.stand === "laeuft"; text: w.bricht ? "Der Umzug hält an …" : "Deine Dateien ziehen um …" }
            Laufbalken { visible: fenster.stand === "laeuft"; prozent: w.prozent }
            RowLayout {
                visible: fenster.stand === "laeuft"
                T { Layout.fillWidth: true; text: w.datei; color: F.neben; elide: Text.ElideMiddle }
                T { text: w.prozent + " %" + (w.rest ? ", " + w.rest : ""); color: F.neben }
            }
            Absatz { visible: fenster.stand === "laeuft"; text: "Lass die Platte so lange angesteckt. Du kannst nebenbei etwas anderes tun." }
            Karte {
                id: sicher
                visible: false
                Absatz { font.weight: Font.DemiBold; text: "Umzug wirklich abbrechen?" }
                Absatz { text: "Was schon kopiert ist, bleibt da. Beim nächsten Mal macht Rastona dort weiter." }
                RowLayout {
                    spacing: 8
                    Knopf { text: "Weitermachen"; betont: true; onClicked: sicher.visible = false }
                    Knopf { text: "Abbrechen"; onClicked: { sicher.visible = false; D.brichAb(); } }
                }
            }

            // ---- Fertig
            Titel { visible: fenster.stand === "fertig"; text: w.text ? "Der Umzug ist nicht fertig geworden" : w.abgebrochen ? "Der Umzug ist abgebrochen" : w.lueckenzahl ? "Fertig, aber etwas fehlt" : "Fertig! Alles ist angekommen." }
            Absatz { visible: fenster.stand === "fertig" && w.text !== ""; text: w.text }
            Absatz {
                visible: fenster.stand === "fertig"
                text: (!w.kopiert ? "Es kam nichts Neues dazu." : w.kopiert === 1 ? "Eine Datei ist neu hier." : w.kopiert + " Dateien sind neu hier.") + (w.schon ? " " + w.schon + (w.schon === 1 ? " war schon da." : " waren schon da.") : "")
                    + (w.umbenannt ? " " + w.umbenannt + (w.umbenannt === 1 ? " hat" : " haben") + " einen neuen Namen bekommen, zum Beispiel mit „(2)“, weil es den alten schon gab oder er zu lang war." : "")
            }
            Karte {
                visible: fenster.stand === "fertig" && w.lueckenzahl > 0
                Absatz { font.weight: Font.DemiBold; text: w.lueckenzahl === 1 ? "Eins fehlt noch:" : w.lueckenzahl + " Dateien oder Ordner fehlen noch:" }
                Repeater {
                    model: w.luecken
                    ColumnLayout {
                        required property var modelData
                        spacing: 0
                        T { Layout.fillWidth: true; text: modelData.name; elide: Text.ElideMiddle }
                        T { Layout.fillWidth: true; text: modelData.grund; color: F.neben; font.pixelSize: 13 }
                    }
                }
                Absatz { visible: w.lueckenzahl > w.luecken.length; color: F.neben; text: "Die anderen stehen im Bericht." }
                Absatz { visible: w.wolke > 0; text: "Was bei OneDrive liegt, lädst du im Browser auf onedrive.live.com herunter." }
                Absatz { visible: w.verwiesen > 0; text: "Was an einer anderen Stelle liegt, holst du von dort: mit „Weitere Platte“ und dann „Ordner aussuchen“." }
                Absatz { font.weight: Font.DemiBold; text: "Behalte die Windows-Platte, bis alles da ist." }
            }
            Karte {
                visible: fenster.stand === "fertig" && w.markenStand !== ""
                Absatz { font.weight: Font.DemiBold; text: "Lesezeichen" }
                Laufbalken { visible: w.markenStand === "laeuft" }
                Absatz { visible: w.markenText !== ""; text: w.markenText }
                Knopf { visible: w.markenStand === "besetzt"; betont: true; text: "Noch einmal"; onClicked: D.lesezeichen() }
                Schritt { visible: w.markenStand === "datei"; nr: 1; text: "Öffne deinen Browser und drücke Strg + Umschalt + O. Die Liste der Lesezeichen geht auf." }
                Schritt { visible: w.markenStand === "datei"; nr: 2; text: "Suche oben „Importieren“. Bei Firefox heißt es „Importieren und Sichern“, dann „Lesezeichen von HTML importieren“." }
                Schritt { visible: w.markenStand === "datei"; nr: 3; text: "Wähle die Datei aus." }
                Knopf { visible: w.markenStand === "datei" && w.ziel !== ""; text: "Browser öffnen"; onClicked: D.oeffneBrowser() }
            }
            Karte {
                visible: fenster.stand === "fertig" && !w.text && !w.abgebrochen
                Absatz { font.weight: Font.DemiBold; text: "Passwörter und Programme" }
                Absatz { text: "Gespeicherte Passwörter kommen nicht mit, denn Windows verschlüsselt sie. Exportiere sie unter Windows in deinem Browser oder melde dich hier neu an. Programme gibt es im Programmladen neu." }
            }
            RowLayout {
                visible: fenster.stand === "fertig" && (D.erweitert || w.lueckenzahl > 0 || w.umbenannt > 0)
                spacing: 8
                Knopf { visible: w.bericht !== ""; text: "Bericht ansehen"; onClicked: D.zeigeBericht() }
                Knopf { visible: D.erweitert && w.marken > 0; text: "Lesezeichen als Datei"; onClicked: D.markenAlsDatei() }
            }

            // ---- Geht nicht
            Titel { visible: fenster.stand === "fehler"; text: "Das hat nicht geklappt" }
            Absatz { visible: fenster.stand === "fehler"; text: w.text }

            Absatz { visible: text !== ""; color: F.akzentwort; font.weight: Font.DemiBold; text: w.zeile }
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
            Knopf { visible: fenster.stand === "platten"; text: "Ordner aussuchen"; onClicked: D.waehleOrdner() }
            Knopf { visible: fenster.stand === "schluessel" || fenster.stand === "wer" || fenster.stand === "auswahl"; text: "Zurück"; onClicked: D.zurueck() }
            Knopf { visible: fenster.stand === "fertig"; text: "Weitere Platte"; onClicked: D.zurPlatte() }
            Item { Layout.fillWidth: true }
            Knopf { text: fenster.stand === "laeuft" ? "Abbrechen" : "Schließen"; enabled: !w.bricht; onClicked: fenster.close() }
            Knopf {
                id: weiter
                visible: ["schluessel", "auswahl", "fertig", "fehler"].includes(fenster.stand)
                betont: true
                enabled: fenster.stand !== "auswahl" || !w.misst && !w.fehlt && !w.leer
                text: ({ schluessel: "Aufschließen", auswahl: w.misst ? "Rastona zählt noch …" : "Umziehen", fertig: "Dateien ansehen", fehler: "Noch einmal" })[fenster.stand] || ""
                onClicked: {
                    if (fenster.stand === "schluessel") D.schluessel(schluessel.text);
                    else if (fenster.stand === "auswahl") D.los();
                    else if (fenster.stand === "fertig") D.zeigeDateien();
                    else D.zurPlatte();
                }
            }
        }
    }
}
