import QtQuick
import ".."

Uebung {
    id: feld
    property bool links: false
    property bool offen: false
    property string farbe: ""
    fertig: farbe !== ""
    hinweis: fertig ? "" : offen ? "Klick jetzt mit der linken Taste auf eine Farbe." : links ? "Das war die linke Taste. Nimm die rechte." : ""
    Flaeche { anchors.fill: parent; TapHandler { onTapped: feld.offen = false } }
    Mausbild { x: 34; anchors.verticalCenter: parent.verticalCenter; teil: feld.offen ? "links" : "rechts" }
    Image {
        id: haus
        x: 200 + (feld.width - 200) * .12
        anchors.verticalCenter: parent.verticalCenter
        width: 180; height: 180
        sourceSize: Qt.size(180, 180)
        source: "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><path d="M20 55h80v58H20z" fill="' + (feld.farbe || "#d9dee2") + '"/><path d="M10 58L60 14l50 44z" fill="#8a4b3a"/><path d="M50 78h20v35H50z" fill="#6b4a35"/><path d="M28 66h15v15H28zM77 66h15v15H77z" fill="#bfe3f5" stroke="#ffffff" stroke-width="2"/></svg>')
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            Accessible.role: Accessible.Button
            Accessible.name: "Haus"
            onPressed: e => {
                feld.links = e.button === Qt.LeftButton;
                feld.offen = !feld.links;
                if (feld.offen) { liste.x = Math.min(haus.x + e.x, feld.width - liste.width - 8); liste.y = Math.max(8, Math.min(haus.y + e.y, feld.height - liste.height - 8)); }
            }
        }
    }
    Rectangle {
        id: liste
        visible: feld.offen
        width: 210; height: zeilen.height + 12
        radius: 8
        color: Thema.grund
        border.width: 1
        border.color: Qt.alpha(Thema.text, .4)
        Column {
            id: zeilen
            x: 6; y: 6
            width: parent.width - 12
            Repeater {
                model: [{ name: "Gelb anmalen", farbe: "#f2c14e" }, { name: "Blau anmalen", farbe: "#6ea8e0" }, { name: "Grün anmalen", farbe: "#7dc383" }]
                Rectangle {
                    id: zeile
                    required property var modelData
                    width: parent.width; height: 46; radius: 6
                    color: Qt.alpha(Thema.text, maus.containsMouse ? .15 : 0)
                    Rectangle { x: 10; anchors.verticalCenter: parent.verticalCenter; width: 20; height: 20; radius: 10; color: zeile.modelData.farbe }
                    Satz { x: 42; anchors.verticalCenter: parent.verticalCenter; text: zeile.modelData.name; px: 17 }
                    MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; Accessible.role: Accessible.MenuItem; Accessible.name: zeile.modelData.name; onClicked: { feld.farbe = zeile.modelData.farbe; feld.offen = false; } }
                }
            }
        }
    }
}
