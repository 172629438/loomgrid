import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs


Button {
    Accessible.name: String(text || "").replace(/&/g, "")
id: btn

property bool primary: false

hoverEnabled: true
implicitHeight: theme.controlHeight
leftPadding: 12
rightPadding: 12
font.pixelSize: theme.fControl
opacity: enabled ? 1.0 : 0.45

contentItem: Text {
    text: btn.text
    font: btn.font
    color: !btn.enabled ? theme.textDisabled
                       : btn.primary ? theme.onAccent : theme.textPrimary
    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
    elide: Text.ElideRight
}

background: Rectangle {
    radius: theme.radiusCtl
    color: !btn.enabled ? theme.disabledBg
           : btn.primary ? (btn.down ? theme.accentPressed
                           : btn.hovered ? theme.accentHover : theme.accent)
           : (btn.down ? theme.surfacePressed
              : btn.hovered ? theme.surfaceHover : theme.surfaceInput)
    border.width: 1
    border.color: btn.primary ? "transparent" : theme.border

    Behavior on color {
        ColorAnimation { duration: theme.motionOn ? (theme.motionHover || theme.dur1) : 0 }
    }
}
    }
