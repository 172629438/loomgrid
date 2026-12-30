import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"
import ".."

LgCheck {
    property var host: null
    id: compactCheck

    font.pixelSize: theme.fControl

    hoverEnabled: true

    padding: 3
    spacing: 7

    palette.windowText: theme.textPrimary
    palette.text: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent

    contentItem: Text {
        leftPadding: compactCheck.indicator.width
                     + compactCheck.spacing

        text: compactCheck.text
        textFormat: Text.PlainText

        font: compactCheck.font

        color: compactCheck.enabled
               ? theme.textPrimary
               : theme.textDisabled

        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
}
