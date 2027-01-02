import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"
import ".."

LgCombo {
    Accessible.name: displayText.length > 0 ? displayText : qsTr("选项")
    property var host: null
    id: choiceBox

    implicitHeight: theme.inputHeight

    font.pixelSize: theme.fControl

    hoverEnabled: true

    palette.text: theme.textPrimary
    palette.buttonText: theme.textPrimary
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.button: theme.surfaceInput
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent

    background: Rectangle {
        radius: theme.radiusCtl

        color: !choiceBox.enabled
               ? theme.disabledBg
               : choiceBox.down
                 ? theme.surfacePressed
                 : choiceBox.hovered
                   ? theme.surfaceHover
                   : theme.surfaceInput

        border.width: choiceBox.visualFocus ? 2 : 1

        border.color: choiceBox.visualFocus
                      ? theme.focus
                      : choiceBox.hovered && choiceBox.enabled
                        ? theme.borderStrong
                        : theme.border
    }

    contentItem: Text {
        leftPadding: 6
        rightPadding: 4

        text: choiceBox.displayText
        textFormat: Text.PlainText

        font: choiceBox.font

        color: choiceBox.enabled
               ? theme.textPrimary
               : theme.textDisabled

        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
}
