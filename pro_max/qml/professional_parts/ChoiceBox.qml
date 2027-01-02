import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

LgCombo {
    Accessible.name: displayText.length > 0 ? displayText : qsTr("选项")
    id: choice

    implicitHeight: theme.inputHeight

    font.pixelSize: theme.fControl

    hoverEnabled: true

    background: Rectangle {
        radius: theme.radiusCtl

        color: !choice.enabled
               ? theme.disabledBg
               : choice.down
                 ? theme.surfacePressed
                 : choice.hovered
                   ? theme.surfaceHover
                   : theme.surfaceInput

        border.width: choice.visualFocus ? 2 : 1

        border.color: choice.visualFocus
                      ? theme.focus
                      : choice.hovered
                        ? theme.borderStrong
                        : theme.border
    }

    contentItem: Text {
        leftPadding: 6
        rightPadding: choice.indicator
                      ? choice.indicator.width + 6
                      : 22

        text: choice.displayText

        color: choice.enabled
               ? theme.textPrimary
               : theme.textDisabled

        font: choice.font

        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        textFormat: Text.PlainText
    }
}
