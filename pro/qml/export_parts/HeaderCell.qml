import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

Text {
    property var host: null
    height: host.headerHeight

    color: host.t.textSecondary

    font.pixelSize: host.t.fTableHeader
    font.weight: Font.DemiBold

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter

    leftPadding: 6
    rightPadding: 6

    textFormat: Text.PlainText
    elide: Text.ElideRight
}
