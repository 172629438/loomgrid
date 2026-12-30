import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

Text {
    property var host: null
    height: host.tableRowHeight

    color: host.t.textPrimary

    font.pixelSize: host.t.fTable

    leftPadding: 6
    rightPadding: 6

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter

    textFormat: Text.PlainText
    elide: Text.ElideRight
}
