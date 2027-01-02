import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

Text {
    property var host: null
    height: host ? host.tableRowHeight : 32

    color: host ? host.t.textPrimary : theme.textPrimary

    font.pixelSize: host ? host.t.fTable : theme.fTable

    leftPadding: 6
    rightPadding: 6

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter

    textFormat: Text.PlainText
    elide: Text.ElideRight
}
