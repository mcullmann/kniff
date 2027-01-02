import QtQuick
import QtQuick.Layouts
import "../dateien"

// Sicherungspunkte des Systems (Timeshift)
ColumnLayout {
    id: r
    property var fenster
    readonly property var s: D.rueckweg
    readonly property bool zu: D.w.beschaeftigt !== ""
    spacing: 12
    RowLayout {
        spacing: 16
        Rectangle { Layout.alignment: Qt.AlignTop; implicitWidth: 60; implicitHeight: 60; radius: 30; color: Qt.alpha(F.akzent, .15); Z { anchors.centerIn: parent; width: 32; height: 32; zeichen: "widerruf"; strich: 1.5; farbe: F.akzentwort } }
        ColumnLayout {
            spacing: 4
            Absatz { text: "Geht nach einem Update etwas nicht mehr?"; font.pixelSize: 20; font.weight: Font.DemiBold; lineHeight: 1 }
            Absatz { text: "Mit einem Sicherungspunkt stellst du Programme und System wieder so hin, wie sie vorher waren. Die Dateien in deinem eigenen Ordner bleiben dabei, wie sie sind. Für die ist das Backup da." }
        }
    }
    Karte {
        visible: r.s.fest || r.s.snapper && !r.s.da
        Absatz { text: r.s.fest ? "Dein Linux hebt das vorige System schon von selbst auf. Wähle beim Einschalten im Startmenü den älteren Eintrag, um zurückzugehen." : "Dein System legt mit „Snapper“ schon Sicherungspunkte an. Beim Einschalten findest du sie im Startmenü des Rechners." }
    }
    Karte {
        visible: !r.s.fest && !(r.s.snapper && !r.s.da)
        abstand: 14
        Zeilenwahl {
            visible: r.s.selbst
            name: "Vor jedem Update einen Punkt anlegen"
            hilfe: r.s.an ? "An. Auch, wenn du Updates außerhalb von Rastona holst." : "Aus"
            Schalter { an: r.s.an; opacity: r.zu ? .4 : 1; onGeklickt: if (!r.zu) { if (r.s.an) D.rueck("aus", ""); else r.fenster.frage("Rückweg einschalten?", "Rastona benutzt dafür das Programm „Timeshift“" + (r.s.da ? "" : " und holt es aus den Quellen deines Systems") + ". Der erste Punkt ist eine Kopie des Systems und braucht so viel Platz wie das System selbst, oft 10 bis 20 GB. Spätere Punkte sind viel kleiner. Es bleiben immer die letzten " + r.s.behalten + " Punkte vor Updates, der älteste davon verschwindet. Andere Punkte löscht Rastona nie von selbst.", "Einschalten", () => D.rueck("einrichten", "")); } }
        }
        Absatz { visible: !r.s.selbst; text: "Deine Paketverwaltung kann Rastona vor Updates nicht Bescheid geben. Lege deshalb vorher selbst einen Punkt an."; font.pixelSize: 13 }
        RowLayout {
            spacing: 12
            Knopf { text: "Jetzt einen Punkt anlegen"; enabled: !r.zu; onClicked: r.s.punkte.length ? D.rueck("punkt", "von Hand") : r.fenster.frage("Ersten Punkt anlegen?", "Der erste Punkt ist eine Kopie des Systems. Er braucht oft 10 bis 20 GB und einige Minuten.", "Anlegen", () => D.rueck("punkt", "von Hand")) }
            Absatz { visible: r.s.fehler !== ""; text: "Beim letzten Mal ging es nicht: " + r.s.fehler; font.pixelSize: 13; color: F.dunkel ? "#ffb066" : "#a04a00" }
        }
        ColumnLayout { visible: D.w.beschaeftigt === "rueckweg"; spacing: 8; Balken {} T { Layout.fillWidth: true; text: D.w.zeile || "Das Passwortfenster wartet auf dich."; color: F.neben } }
    }
    Karte {
        visible: r.s.punkte.length > 0
        abstand: 4
        T { Layout.bottomMargin: 6; text: "Deine Sicherungspunkte"; font.pixelSize: 16; font.weight: Font.DemiBold }
        Repeater {
            model: r.s.punkte
            RowLayout {
                id: p
                required property var modelData
                spacing: 10
                Z { zeichen: "uhr"; farbe: F.neben }
                T { text: p.modelData.wann; font.pixelSize: 14 }
                T { Layout.fillWidth: true; text: p.modelData.text; color: F.neben }
                Taster { visible: D.w.bastler; zeichen: "muell"; hilfe: "Diesen Punkt löschen"; enabled: !r.zu; onClicked: r.fenster.frage("Diesen Punkt löschen?", "Zu " + p.modelData.wann + " kannst du dann nicht mehr zurück.", "Löschen", () => D.rueck("loesche", p.modelData.name)) }
                Knopf { text: "Hierher zurück"; enabled: !r.zu; onClicked: r.fenster.frage("Zu diesem Punkt zurück?", "Programme und System sind danach wieder so wie " + p.modelData.wann + ". Die Dateien in deinem eigenen Ordner bleiben, wie sie jetzt sind. Rastona sieht erst nach, ob sonst etwas verloren ginge, und fragt dann noch einmal. Ist nichts dabei, geht es gleich los: Der Rechner startet von selbst neu. Speichere also jetzt alles. Rastona legt vorher noch einen Punkt an, damit du auch wieder nach vorn kannst.", "Zurückgehen und neu starten", () => D.rueck("zurueck", p.modelData.name)) }
            }
        }
    }
    Karte {
        T { text: "Und wenn der Rechner gar nicht mehr startet?"; font.pixelSize: 16; font.weight: Font.DemiBold }
        Repeater {
            model: ["Starte von einem USB-Stick mit Linux Mint. Das ist der Stick, mit dem du Mint eingerichtet hast.", "Öffne dort im Startmenü „Timeshift“ und wähle die Festplatte deines Rechners.", "Wähle einen Punkt und klicke auf „Wiederherstellen“."]
            RowLayout { required property var modelData; required property int index; spacing: 10; T { Layout.alignment: Qt.AlignTop; text: (index + 1) + "."; font.pixelSize: 14; font.weight: Font.Bold; color: F.akzentwort } Absatz { text: modelData } }
        }
    }
    Karte {
        visible: D.w.bastler && r.s.selbst
        abstand: 12
        T { text: "Für Experten"; font.pixelSize: 16; font.weight: Font.DemiBold }
        Zeilenwahl { name: "So viele Punkte vor Updates bleiben"; Taster { wort: r.s.behalten; klappt: true; enabled: !r.zu; onClicked: { const q = mapToItem(null, 0, height + 4); r.fenster.menue.zeige([1, 2, 3, 5, 10, 20].map(n => ({ name: String(n), haken: r.s.behalten === n, tu: () => D.rueck("behalten", String(n)) })), q.x, q.y); } } }
        Zeilenwahl { name: "Mindestabstand"; hilfe: "Mehrere Updates kurz nacheinander teilen sich einen Punkt."; Taster { wort: r.s.pause ? r.s.pause + " Stunden" : "Keiner"; klappt: true; enabled: !r.zu; onClicked: { const q = mapToItem(null, 0, height + 4); r.fenster.menue.zeige([0, 1, 6, 24, 72].map(n => ({ name: n ? n + " Stunden" : "Keiner", haken: r.s.pause === n, tu: () => D.rueck("pause", String(n)) })), q.x, q.y); } } }
        Absatz { color: F.neben; font.pixelSize: 13; text: "Alles Weitere (Zeitpläne, andere Platte, Ausnahmen) stellst du in „Timeshift“ selbst ein. Rastona hält sich daran. Im Terminal: sudo /usr/share/rastona/rueckweg" }
    }
}
