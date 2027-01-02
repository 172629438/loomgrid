import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Label {
    property var host
id: valueLabel

color: host.ink
textFormat: Text.PlainText
elide: Text.ElideRight
verticalAlignment: Text.AlignVCenter

HoverHandler {
    id: valueHover
}

ToolTip.visible: valueHover.hovered
                 && valueLabel.truncated
                 && valueLabel.text.length > 0
ToolTip.delay: 400
ToolTip.text: valueLabel.text
    }
