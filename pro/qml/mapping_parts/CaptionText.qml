import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"
import ".."

Text {
    property var host: null
    color: theme.textSecondary
    font.pixelSize: theme.fCaption
    textFormat: Text.PlainText
    verticalAlignment: Text.AlignVCenter
    elide: Text.ElideRight
}
