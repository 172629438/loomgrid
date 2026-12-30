import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"
import ".."

LgRadio {
    property var host: null
    id: formatRadio

    property string formatValue: ""

    Layout.fillWidth: true
    Layout.minimumWidth: 0
    Layout.preferredHeight: 31

    ButtonGroup.group: formatGroup

    checked: host.fmt === formatValue

    font.pixelSize: theme.fControl

    padding: 4
    spacing: 8

    hoverEnabled: true

    palette.windowText: theme.textPrimary
    palette.text: theme.textPrimary
    palette.highlight: theme.accent

    background: Rectangle {
        radius: theme.radiusCtl

        color: formatRadio.down
               ? theme.surfacePressed
               : formatRadio.hovered && formatRadio.enabled
                 ? theme.surfaceHover
                 : theme.transparent

        border.width: formatRadio.visualFocus ? 2 : 0
        border.color: theme.focus
    }

    contentItem: Text {
        leftPadding: formatRadio.indicator.width
                     + formatRadio.spacing

        text: formatRadio.text
        textFormat: Text.PlainText

        font.pixelSize: theme.fControl

        font.weight: formatRadio.checked
                     ? Font.DemiBold
                     : Font.Normal

        color: formatRadio.enabled
               ? theme.textPrimary
               : theme.textDisabled

        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }

    onClicked: host.changeFormat(formatValue)

    ToolTip.visible: hovered
    ToolTip.delay: 650
    ToolTip.text: text
}
