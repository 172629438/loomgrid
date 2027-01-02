import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"


Button {
id: control

property bool selected: false
property string tip: ""

hoverEnabled: true

implicitHeight: 30

implicitWidth: Math.max(
    30,
    contentItem.implicitWidth + leftPadding + rightPadding
)

leftPadding: 9
rightPadding: 9
topPadding: 0
bottomPadding: 0

font.pixelSize: theme.fControl
font.bold: selected

Accessible.name: text

background: Rectangle {
    radius: theme.radiusCtl

    color: {
        if (!control.enabled)
            return theme.transparent

        if (control.down)
            return theme.surfacePressed

        if (control.selected)
            return control.hovered
                   ? theme.selectionHover
                   : theme.selection

        return control.hovered
               ? theme.surfaceHover
               : theme.transparent
    }

    border.width: control.visualFocus ? 2 : 1

    border.color: control.visualFocus
                  ? theme.focus
                  : control.selected
                    ? theme.accent
                    : theme.transparent
}

contentItem: Text {
    text: control.text
    font: control.font

    color: !control.enabled
           ? theme.textDisabled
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
