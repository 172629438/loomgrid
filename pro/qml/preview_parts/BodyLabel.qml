pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

Label {
    property var host: null
    color: theme.textPrimary
    font.pixelSize: host.px(theme.fBody, 13)
    verticalAlignment: Text.AlignVCenter
    textFormat: Text.PlainText
}
