import QtQuick
import QtQuick.Layouts
import ".."

// Alle Einstellungen in eine Datei, Profile zum Umschalten, zurück auf Anfang.
Column {
    id: seite
    spacing: 20
    property string fragt: ""
    Karte {
        width: parent.width
        titel: "In eine Datei"
        Stellzeile { width: parent.width; z_: ({ name: "Alles sichern", hilfe: "Skins, Tasten, Regeln, Bildschirme, alle Einstellungen. Widgets und Passwörter sind nicht dabei.", art: "knopf", bild: "runterladen" }); wert: "Datei speichern …"; onGeaendert: Werk.sichere() }
        Stellzeile { width: parent.width; strich: true; z_: ({ name: "Gesicherte Datei laden", hilfe: "Ersetzt alles Jetzige. Nimm nur Dateien, denen du traust: Sie können Befehle enthalten.", art: "knopf", bild: "ordner" }); wert: "Datei öffnen …"; onGeaendert: Werk.lade() }
        Stellzeile { width: parent.width; strich: true; visible: Werk.gibtVorher; z_: ({ name: "Letztes Laden rückgängig machen", art: "knopf", bild: "widerruf" }); wert: "Rückgängig"; onGeaendert: Werk.ladeVorher() }
    }
    Karte {
        width: parent.width
        titel: "Profile"
        Repeater {
            model: Werk.profile
            Stellzeile {
                required property string modelData
                required property int index
                width: parent.width
                strich: index > 0
                z_: ({ name: modelData, art: "knopf", bild: "person", knoepfe: [{ id: "neu", name: "Mit dem jetzigen Stand überschreiben", bild: "stift", frage: "„" + modelData + "“ mit dem jetzigen Stand überschreiben?" }, { id: "weg", name: "Löschen", bild: "muell", frage: "Profil „" + modelData + "“ löschen?" }] })
                wert: "Einschalten"
                onGeaendert: Werk.ladeProfil(modelData)
                onKnopf: k => k === "weg" ? Werk.wegProfil(modelData) : Werk.merkeProfil(modelData)
            }
        }
        Item {
            width: parent.width; height: 62
            RowLayout {
                anchors { fill: parent; leftMargin: 16; rightMargin: 14 }
                spacing: 10
                Eingabe { id: name; Layout.fillWidth: true; font.pixelSize: 14; placeholderText: "Name, zum Beispiel: Schule"; Accessible.name: "Name des Profils"; onAccepted: merke.clicked() }
                Knopf { id: merke; enabled: name.text.trim() !== "" && !Werk.profile.includes(name.text.trim()); text: "Jetzigen Stand merken"; bild: "plus"; onClicked: { Werk.merkeProfil(name.text); name.text = ""; } }
            }
        }
    }
    Karte {
        width: parent.width
        titel: "Von vorn"
        Stellzeile {
            width: parent.width
            z_: ({ name: "Alles auf Anfang", hilfe: "Skins, Tasten, Regeln und Einstellungen wie am ersten Tag. Programme, Gelerntes und Bildschirme bleiben.", art: "info", bild: "neustart", knoepfe: [{ id: "los", name: "Zurücksetzen", bild: "neustart", frage: "Wirklich alles zurücksetzen?" }] })
            wert: ""
            onKnopf: Werk.allesZurueck()
        }
    }
}
