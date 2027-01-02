import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

LgRadio {
    property var host
id: formatChoice

Layout.fillWidth: true
Layout.minimumWidth: 0

implicitHeight: 29
leftPadding: 0
rightPadding: 0
topPadding: 0
bottomPadding: 0
spacing: 7

hoverEnabled: true

contentItem: Label {
    leftPadding: formatChoice.indicator.width
                 + formatChoice.spacing

    text: formatChoice.text
    font: formatChoice.font

    color: formatChoice.enabled ? host.ink : host.muted

    verticalAlignment: Text.AlignVCenter
    elide: Text.ElideRight
    textFormat: Text.PlainText
}

ToolTip.visible: hovered
                 && contentItem.truncated
ToolTip.delay: 450
ToolTip.text: text
    }
