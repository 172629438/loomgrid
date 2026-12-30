pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

Button {
    property var host: null
    id: chip

    property color chipColor: "white"
    property string hint: ""

    implicitWidth: 28
    implicitHeight: 26

    padding: 0

    hoverEnabled: true
    focusPolicy: Qt.StrongFocus

    ToolTip.visible: hovered && hint.length > 0
    ToolTip.text: hint + " · " + String(chipColor)
    ToolTip.delay: 350

    Accessible.name: hint

    background: Rectangle {
        radius: theme.radiusCtl

        color: chip.chipColor

        border.width: chip.hovered || chip.visualFocus ? 2 : 1

        border.color: chip.hovered || chip.visualFocus
            ? theme.accent
            : theme.borderStrong
    }
}
