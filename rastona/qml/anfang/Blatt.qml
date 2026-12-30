import QtQuick
import ".."

// Seite zum Lesen. Passt nicht alles hinein, rollt „Weiter“ erst nach unten: Wer noch nicht rollen kann, übersieht so nichts.
Rollfeld {
    readonly property real unten: Math.max(0, contentHeight - height)
    readonly property bool mehr: contentItem.contentY < unten - 12
    function rolleWeiter() { contentItem.contentY = Math.min(unten, contentItem.contentY + height * .8); }
}
