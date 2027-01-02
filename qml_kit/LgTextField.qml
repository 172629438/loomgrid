import QtQuick
import QtQuick.Controls

// 统一文本输入：圆角输入面 + 悬停/焦点描边过渡 + 主题化选区。
TextField {
    id: control

    // 无障碍：没有显式标签时用占位文案当读屏名称。
    Accessible.name: placeholderText
    implicitHeight: theme.inputHeight
    font.pixelSize: theme.fControl
    color: control.enabled ? theme.textPrimary : theme.textDisabled
    placeholderTextColor: theme.textTertiary
    selectionColor: theme.accent
    selectedTextColor: theme.onAccent
    verticalAlignment: TextInput.AlignVCenter
    leftPadding: 10
    rightPadding: 10
    topPadding: 0
    bottomPadding: 0
    hoverEnabled: true
    selectByMouse: true

    background: Rectangle {
        radius: theme.radiusCtl
        color: control.enabled ? theme.surfaceInput : theme.disabledBg
        border.width: control.activeFocus ? 2 : 1
        border.color: !control.enabled
                      ? theme.border
                      : control.activeFocus
                        ? theme.focus
                        : control.hovered ? theme.borderStrong : theme.border

        Behavior on color {
            ColorAnimation { duration: theme.motionOn ? (theme.motionHover || theme.dur1) : 0 }
        }
        Behavior on border.color {
            ColorAnimation { duration: theme.motionOn ? (theme.motionHover || theme.dur1) : 0 }
        }
    }
}
