import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

LgTextField {
    property var host: null
    id: field

    implicitHeight: host.t.inputHeight

    color: host.t.textPrimary
    placeholderTextColor: host.t.textTertiary

    font.pixelSize: host.t.fControl

    selectByMouse: true

    leftPadding: 10
    rightPadding: 10

    selectionColor: host.t.accent
    selectedTextColor: host.t.onAccent

    background: Rectangle {
        color: host.t.surfaceInput

        radius: host.t.radiusCtl

        border.width: field.activeFocus ? 2 : 1

        border.color: field.activeFocus
                      ? host.t.focus
                      : host.t.border
    }
}
