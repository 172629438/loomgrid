pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

Label {
    property var host: null
    color: theme.warn
    font.pixelSize: host.px(theme.fCaption, 12)
    wrapMode: Text.Wrap
    textFormat: Text.PlainText
}
