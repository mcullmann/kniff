import QtQuick
import "Worte.js" as Worte

// Was jedes Widget von seiner Fläche wissen muss: die Uhrzeit und die Termine nach Tagen.
Item {
    id: lauf
    property date jetzt: new Date()
    readonly property string heute: Worte.schluessel(jetzt)
    readonly property var termine: Widgets.termine
    // Tag -> Termine; mehrtägige stehen an jedem ihrer Tage
    readonly property var nachTag: {
        const aus = {};
        for (const t of termine) {
            const d = Worte.ausSchluessel(t.tag);
            for (let i = 0; i < 62; i++) {
                const s = Worte.schluessel(d);
                if (s > t.letzter) break;
                (aus[s] = aus[s] || []).push(t);
                d.setDate(d.getDate() + 1);
            }
        }
        return aus;
    }
    // Nur die Fläche hinter der Uhr kann mehr als das.
    readonly property bool aendern: false
    readonly property var anzahl: []
    signal blaettere(int um)
    Timer { interval: 1000 - new Date().getMilliseconds(); running: true; repeat: true; onTriggered: { lauf.jetzt = new Date(); interval = 1000 - lauf.jetzt.getMilliseconds(); } }
}
