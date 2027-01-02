import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Button {
    Accessible.name: String(text || "").replace(/&/g, "")
    id: control

    property bool primary: false
    property bool subtle: false
    property string hint: ""

    implicitHeight: primary
                    ? theme.primaryHeight
                    : theme.controlHeight

    leftPadding: 13
    rightPadding: 13
    topPadding: 4
    bottomPadding: 4

    hoverEnabled: true

    contentItem: Text {
        text: control.text

        color: !control.enabled
               ? theme.textDisabled
               : control.primary
                 ? theme.onAccent
                 : control.subtle
                   ? theme.accent
                   : theme.textPrimary

        font.pixelSize: theme.fControl
        font.weight: control.primary
                     ? Font.DemiBold
                     : Font.Normal

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        elide: Text.ElideRight
        textFormat: Text.PlainText
    }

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

            return control.hovered
                    ? theme.borderStrong
                    : theme.border
        }
    }

    ToolTip.visible: hovered && hint.length > 0
    ToolTip.delay: 500
    ToolTip.text: hint
}
