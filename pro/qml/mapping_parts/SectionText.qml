import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"
import ".."

Text {
    property var host: null
    color: theme.textPrimary
    font.pixelSize: theme.fSectionTitle
    font.weight: Font.DemiBold
    textFormat: Text.PlainText
    verticalAlignment: Text.AlignVCenter
    elide: Text.ElideRight
}
