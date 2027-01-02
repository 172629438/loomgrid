import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../strategy" as Strategy
import "../../../qml_kit"


Button {
id: control

property bool primary: false
property bool subtle: false
property bool selected: false
property string tip: ""

hoverEnabled: true

implicitHeight: control.primary
                ? theme.primaryHeight
                : theme.controlHeight

implicitWidth: Math.max(
    32,
    contentItem.implicitWidth + leftPadding + rightPadding
)

leftPadding: 12
rightPadding: 12
topPadding: 0
bottomPadding: 0

font.pixelSize: theme.fControl
font.bold: primary || selected

Accessible.name: text

background: Rectangle {
    radius: theme.radiusCtl

    color: {
        if (!control.enabled)
            return control.subtle
                   ? theme.transparent
                   : theme.disabledBg

        if (control.primary) {
            if (control.down)
                return theme.accentPressed

            if (control.hovered)
                return theme.accentHover

            return theme.accent
        }

        if (control.down)
            return theme.surfacePressed

        if (control.selected)
            return control.hovered
                   ? theme.selectionHover
                   : theme.selection

        if (control.hovered)
            return theme.surfaceHover

        return control.subtle
               ? theme.transparent
               : theme.surfaceRaised
    }

    border.width: control.visualFocus ? 2 : 1

    border.color: {
        if (control.visualFocus)
            return theme.focus

        if (control.primary || control.subtle)
            return theme.transparent

        if (control.selected)
            return theme.accent

        return theme.border
    }
}

contentItem: Text {
    text: control.text

    font: control.font

    color: !control.enabled
           ? theme.textDisabled
           : control.primary
             ? theme.onAccent
             : control.selected
               ? theme.accent
               : theme.textPrimary

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter

    textFormat: Text.PlainText
    elide: Text.ElideRight
}

ToolTip.visible: hovered && tip.length > 0
ToolTip.delay: 500
ToolTip.text: tip
    }
