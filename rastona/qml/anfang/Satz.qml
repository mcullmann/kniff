import QtQuick
import ".."

// Text in der Größe, die sich oben im Fenster umschalten lässt.
Schrift {
    property int px: 18
    font.pixelSize: Math.round(px * (Anfang.gross ? 1.25 : 1))
    wrapMode: Text.WordWrap
}
