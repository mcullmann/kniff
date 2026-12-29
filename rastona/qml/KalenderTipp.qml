import QtQuick

// Solange kein fremder Kalender verbunden ist: ein Weg dorthin, der sich wegklicken lässt.
WidgetTipp {
    required property var karte
    kennung: "widget-kalender"
    passt: !karte.einstellen && Widgets.kalender.length === 0
    text: "Hast du schon einen Kalender, zum Beispiel bei Google, Apple oder Outlook? Dann zeige ihn hier mit an."
    knopf: "Kalender hinzufügen"
    onGedrueckt: karte.einstellen = true
}
