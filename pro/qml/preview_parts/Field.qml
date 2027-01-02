pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

LgTextField {
    Accessible.name: placeholderText.length > 0 ? placeholderText : qsTr("输入")
    property var host: null
    id: field

    implicitHeight: theme.inputHeight

    leftPadding: 10
    rightPadding: 10

    selectByMouse: true
    hoverEnabled: true

    color: enabled ? theme.textPrimary : theme.textDisabled
    placeholderTextColor: theme.textTertiary

    font.pixelSize: host ? host.px(theme.fControl, 13) : theme.fControl

    background: Rectangle {
        radius: theme.radiusCtl

        color: field.enabled
            ? theme.surfaceInput
            : theme.disabledBg

        border.width: 1

        border.color: field.activeFocus
            ? theme.focus
            : field.hovered
              ? theme.borderStrong
              : theme.border

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            anchors.leftMargin: 2
            anchors.rightMargin: 2

            height: 2
            radius: 1

            visible: field.activeFocus
            color: theme.accent
        }
    }
}
