import QtQuick
import QtQuick.Layouts
import "Lupe.js" as Lupe

// Der Papierkorb als Symbol, so groß wie die Programme. Dateien lassen sich hineinziehen.
Item {
    id: korb
    required property var leiste
    property real zeigerort: 0
    property real kraft: 0
    property var lupenrand: [-1e5, 1e5]
    readonly property var s: leiste.skin.symbole
    readonly property int g: Math.round(Math.min(s.groesse, leiste.dicke - (s.form === "glanz" ? 18 : 10)) * (s.form === "glanz" ? .74 : 1))
    readonly property int lang: Math.max(g + 18, 40)
    readonly property bool ruhig: Thema.dauer === 0
    readonly property string effekt: ruhig ? "keiner" : leiste.w.mauseffekt
    readonly property var lupe: effekt === "lupe" && kraft > 0
        ? Lupe.mass((leiste.hochkant ? y + height / 2 : x + width / 2), lang, g, zeigerort, leiste.w.lupenweite, 1 + (leiste.w.lupenstaerke / 100 - 1) * kraft, lupenrand[0], lupenrand[1]) : Lupe.aus
    Layout.preferredWidth: leiste.hochkant ? leiste.dicke : lang
    Layout.preferredHeight: leiste.hochkant ? lang : leiste.dicke
    Accessible.role: Accessible.Button
    Accessible.name: "Papierkorb"
    Accessible.onPressAction: Korb.oeffne()
    Lasche {
        anchors.fill: parent
        fest: korb.leiste.fest
        ecke: korb.leiste.ecke
        anchors.margins: korb.leiste.fest ? 0 : 4
        farbe: ziel.containsDrag ? Qt.alpha(korb.leiste.l.akzent, .5) : Qt.alpha(korb.leiste.l.text, maus.containsMouse ? .1 : 0)
    }
    Bild {
        anchors.centerIn: parent
        width: korb.g; height: korb.g
        readonly property real mal: korb.effekt === "lupe" ? korb.leiste.w.lupenstaerke / 100 : 1
        sourceSize: Qt.size(Math.round(width * mal), Math.round(height * mal))
        source: "image://rastona/korb/" + (Korb.voll ? "voll" : "leer")
        transformOrigin: ({ unten: Item.Bottom, oben: Item.Top, links: Item.Left, rechts: Item.Right })[korb.leiste.lage.seite]
        transform: Translate { x: korb.leiste.hochkant ? 0 : korb.lupe.weiter; y: korb.leiste.hochkant ? korb.lupe.weiter : 0 }
        scale: korb.effekt === "lupe" ? korb.lupe.gross : ziel.containsDrag || maus.containsMouse && korb.effekt !== "keiner" ? 1.08 : 1
        Behavior on scale { enabled: korb.effekt !== "lupe"; NumberAnimation { duration: korb.leiste.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
    }
    MouseArea {
        id: maus
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: e => {
            if (e.button === Qt.LeftButton) { Korb.oeffne(); return; }
            const p = korb.mapToGlobal(0, 0);
            K.menueGezeigt({ zeilen: [
                { name: "Öffnen", bild: "ordner", tun: () => Korb.oeffne() },
                { name: "Papierkorb leeren", bild: "muell", aktiv: Korb.voll, frage: true, unter: Korb.voll ? [{ name: "Ja, alles endgültig löschen", bild: "muell", tun: () => Korb.leere() }] : [] }
            ] }, p.x, p.y);
        }
    }
    DropArea {
        id: ziel
        anchors.fill: parent
        keys: ["text/uri-list"]
        // Kein „Verschieben“: Sonst löscht manches Programm die Datei selbst, bevor sie im Papierkorb liegt.
        onDropped: d => { Korb.wirf(d.urls.map(String)); d.accept(Qt.CopyAction); }
    }
    Hinweis { wo: korb; ueber: korb.effekt === "lupe" ? Math.max(0, korb.g * (korb.leiste.w.lupenstaerke / 100 - 1) - (korb.leiste.dicke - korb.g) / 2) : 0; zeigen: maus.containsMouse && K.modus === ""; text: Korb.voll ? "Papierkorb" : "Papierkorb (leer)" }
}
