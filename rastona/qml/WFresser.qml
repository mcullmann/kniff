import QtQuick
import QtQuick.Layouts

// Die größten Fresser als Kachelbild. Ein Klick auf das Bild öffnet das Programm „Fresser“.
ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Fresser"
    readonly property var o: karte.o
    readonly property string was: o.was
    readonly property var f: Widgets.fresser
    readonly property var platte: karte.daten
    readonly property var liste: was === "platte" ? platte.liste || [] : f[was] || []
    readonly property var bild: {
        const l = liste.slice(0, o.anzahl).map(z => ({ name: z.name, bild: z.bild || "", wert: z.wert, still: false }));
        const summe = l.reduce((s, z) => s + z.wert, 0), alles = was === "platte" ? platte.summe || 0 : f[was + "alle"] || 0;
        if ((l.length || was === "ram") && alles - summe > alles * .01) l.push({ name: was === "platte" ? "Anderes" : "System und Kleines", bild: "", wert: alles - summe, still: true });
        return l;
    }
    readonly property var plaetze: Widgets.kacheln(bild.map(z => z.wert), flaeche.width, flaeche.height)
    function groesse(b) { return b >= 1e9 ? (b / 1e9).toFixed(1).replace(".", ",") + " GB" : Math.round(b / 1e6) + " MB"; }
    function text(w) { return was === "cpu" ? (w >= 9.95 ? Math.round(w) : w.toFixed(1).replace(".", ",")) + " %" : groesse(w); }
    spacing: 8
    RowLayout {
        spacing: 4
        Repeater {
            model: [["platte", "Platz"], ["ram", "RAM"], ["cpu", "Prozessor"]]
            Rectangle {
                id: r
                required property var modelData
                readonly property bool an: feld.was === modelData[0]
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: 28
                radius: Math.min(Thema.ecke, 8)
                color: an ? Thema.akzent : Qt.alpha(Thema.text, rm.containsMouse ? .16 : .08)
                border.width: activeFocus ? 2 : 0; border.color: Thema.text
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData[1]
                Accessible.onPressAction: nimm()
                Keys.onSpacePressed: nimm()
                Keys.onReturnPressed: nimm()
                function nimm() { feld.karte.setze("was", modelData[0]); }
                Schrift { anchors.centerIn: parent; text: r.modelData[1]; font.pixelSize: 13; font.weight: r.an ? Font.DemiBold : Font.Normal; color: r.an ? Thema.akzenttext : Thema.text }
                MouseArea { id: rm; anchors.fill: parent; hoverEnabled: true; onClicked: r.nimm() }
            }
        }
    }
    Item {
        id: flaeche
        Layout.fillWidth: true
        implicitHeight: feld.karte.raum ? Math.max(60, feld.karte.raum - 62) : feld.o.hoehe
        Accessible.role: Accessible.Button
        Accessible.name: "Fresser öffnen"
        Accessible.onPressAction: K.starte("tue:fresser-" + feld.was)
        Repeater {
            model: feld.bild.length
            Rectangle {
                id: q
                required property int index
                readonly property var dies: feld.bild[index] || ({ name: "", bild: "", wert: 0, still: true })
                readonly property var p: feld.plaetze[index] || [0, 0, 0, 0]
                readonly property bool gross: height > 74 && width > 60
                x: p[0] + 1.5; y: p[1] + 1.5; width: Math.max(1, p[2] - 3); height: Math.max(1, p[3] - 3)
                radius: Math.min(Thema.ecke, 7, height / 4)
                color: dies.still ? Qt.alpha(Thema.text, .08) : Qt.alpha(Thema.akzent, Math.max(.16, .46 - index * .05))
                border.width: 1; border.color: dies.still ? Qt.alpha(Thema.text, .14) : Qt.alpha(Thema.akzent, .55)
                Behavior on x { NumberAnimation { duration: 200; easing.type: Easing.InOutQuad } }
                Behavior on y { NumberAnimation { duration: 200; easing.type: Easing.InOutQuad } }
                Behavior on width { NumberAnimation { duration: 200; easing.type: Easing.InOutQuad } }
                Behavior on height { NumberAnimation { duration: 200; easing.type: Easing.InOutQuad } }
                Bild { id: b; visible: q.gross && q.dies.bild !== ""; x: 7; y: 7; width: 24; height: 24; symbol: visible ? q.dies.bild : "" }
                Schrift { id: n; visible: q.width > 40 && q.height > 18; x: 7; y: b.visible ? 34 : q.height > 38 ? 5 : (q.height - implicitHeight) / 2; width: q.width - 12; text: q.dies.name; font.pixelSize: 13; elide: Text.ElideRight; color: feld.karte.text }
                Schrift { visible: n.visible && q.height > n.y + 34; x: 7; y: n.y + 16; width: q.width - 12; text: feld.text(q.dies.wert); font.pixelSize: 12; elide: Text.ElideRight; color: feld.karte.text; opacity: .85 }
            }
        }
        Schrift {
            visible: feld.bild.length === 0
            anchors.centerIn: parent
            width: parent.width - 20
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap
            color: feld.karte.neben
            text: feld.karte.daten.fehler && feld.was === "platte" ? "" : feld.was === "platte" ? "Misst deine Dateien …" : feld.was === "cpu" && feld.f.cpu ? "Gerade ist nichts zu tun." : "Misst …"
        }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: K.starte("tue:fresser-" + feld.was) }
    }
    Schrift {
        Layout.fillWidth: true
        font.pixelSize: 13; color: feld.karte.neben; elide: Text.ElideRight
        text: feld.was === "platte" ? (feld.platte.frei ? feld.groesse(feld.platte.frei) + " frei, gemessen " + new Date(feld.platte.gemessen * 1000).toLocaleString(Qt.locale("de_DE"), "d. MMM, HH:mm") + (feld.platte.ganz ? "" : " (nicht fertig geworden)") : "")
            : feld.f.zahlen ? (feld.was === "ram" ? feld.groesse(feld.f.zahlen.frei) + " von " + feld.groesse(feld.f.zahlen.ram) + " frei" : "Der Prozessor ist zu " + feld.text(feld.f.zahlen.last) + " beschäftigt") : ""
    }
}
