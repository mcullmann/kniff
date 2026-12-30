import QtQuick

// Was alle Übungen gemeinsam haben. Eine Übung meldet nur, dass sie geschafft ist; weitergehen darf man immer.
Item {
    property var mit: ({})              // Angaben aus daten/anfang.json
    property bool fertig: false
    property string hinweis: ""         // hilft, wenn etwas noch nicht klappt
}
