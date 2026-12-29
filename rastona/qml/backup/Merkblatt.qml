import QtQuick
import QtQuick.Layouts
import "../dateien"

ColumnLayout {
    spacing: 14
    component Frage: Karte { property string f; property string a; T { Layout.fillWidth: true; text: f; font.pixelSize: 15; font.weight: Font.DemiBold; wrapMode: Text.Wrap } Absatz { text: a } }
    Absatz { text: "Backup kurz erklärt"; font.pixelSize: 21; font.weight: Font.DemiBold; lineHeight: 1 }
    Karte {
        Absatz { text: "Die Merkregel heißt 3-2-1"; font.weight: Font.DemiBold; font.pixelSize: 15 }
        RowLayout {
            spacing: 12
            Repeater {
                model: [["3", "Hab alles dreimal: auf dem Rechner und in zwei Backups."], ["2", "Nimm zwei verschiedene Geräte, zum Beispiel zwei Platten."], ["1", "Bring eine davon woanders hin, etwa zu den Großeltern."]]
                Rectangle {
                    required property var modelData
                    Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true; implicitHeight: mt.implicitHeight + 60; radius: F.klein; color: Qt.alpha(F.akzent, .1)
                    T { x: 12; y: 6; text: modelData[0]; font.pixelSize: 30; font.weight: Font.Bold; color: F.akzentwort }
                    Absatz { id: mt; x: 12; y: 48; width: parent.width - 24; text: modelData[1]; font.pixelSize: 13 }
                }
            }
        }
        Absatz { color: F.neben; font.pixelSize: 13; text: "Ein einziges Backup ist schon viel besser als keins. Fang damit an." }
    }
    Frage { f: "Was ist ein Stand?"; a: "Jedes Backup merkt sich, wie alles in diesem Moment aussah. So kannst du auch die Fassung von letzter Woche zurückholen. Platz braucht dabei nur, was sich geändert hat." }
    Frage { f: "Kann beim Zurückholen etwas verloren gehen?"; a: "Nein. Rastona überschreibt nichts still. Gibt es eine Datei schon und ist sie anders, liegen danach beide nebeneinander. Du kannst auch alles in einen neuen Ordner holen." }
    Frage { f: "Reicht es, wenn meine Dateien in einer Cloud liegen?"; a: "Nicht ganz. Löschst du dort etwas, ist es nach einiger Zeit überall weg. Ein Backup hebt es weiter auf." }
    Frage { f: "Soll die Platte immer dranbleiben?"; a: "Besser nicht. Ein Blitz oder ein Schadprogramm könnte sonst beides treffen. Stecke sie an, warte auf „Fertig“ und zieh sie wieder ab." }
    Frage { f: "Backup oder Rückweg?"; a: "Das Backup rettet deine Dateien. Der Rückweg rettet dein System nach einem missglückten Update. Am besten hast du beides." }
    Frage { f: "Passwort und Zettel sind weg. Was nun?"; a: "Dann kann niemand das Backup öffnen, auch Rastona nicht. Solange dein Rechner läuft, kennt Rastona das Passwort noch: Mach dir unter „Meine Dateien“ einen neuen Rettungszettel." }
}
