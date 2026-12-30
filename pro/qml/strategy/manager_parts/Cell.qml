pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

Basic.Label {
    property var host: null
    id: cell

    property var textStyle: theme.fTable
    property bool strong: false

    Layout.fillWidth: true
    Layout.minimumWidth: 0
    Layout.preferredWidth: 100

    color: theme.textPrimary

    font: typeof textStyle === "number"
          ? Qt.font({
              pixelSize: textStyle,
              weight: strong ? Font.DemiBold : Font.Normal
          })
          : textStyle

    textFormat: Text.PlainText
    elide: Text.ElideRight
    maximumLineCount: 1

    verticalAlignment: Text.AlignVCenter

    ToolTip.visible: cellHover.hovered && cell.truncated
    ToolTip.delay: 450
    ToolTip.text: cell.text

    HoverHandler {
        id: cellHover
    }
}
