import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

Text {
    property var host: null
    color: host.t.textSecondary

    font.pixelSize: host.t.fCaption

    textFormat: Text.PlainText
    verticalAlignment: Text.AlignVCenter
    elide: Text.ElideRight
}
