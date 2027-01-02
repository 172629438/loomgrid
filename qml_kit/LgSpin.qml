import QtQuick
import QtQuick.Controls

// 统一数值步进器：同一圆角输入面 + 右侧上下几何箭头（不用默认 +/- 块）。
SpinBox {
    id: control

    // 无障碍：读屏名称带上当前数值。
    Accessible.name: qsTr("数值 ") + String(value)
    implicitHeight: theme.inputHeight
    font.pixelSize: theme.fControl
    editable: true
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    padding: 6

    readonly property int motionDur: theme.motionOn
        ? (theme.motionHover || theme.dur1) : 0

    background: Rectangle {
        implicitWidth: 124
        implicitHeight: theme.inputHeight
        radius: theme.radiusCtl
        color: control.enabled ? theme.surfaceInput : theme.disabledBg
        border.width: control.visualFocus ? 2 : 1
        border.color: !control.enabled ? theme.border
                      : control.visualFocus ? theme.focus
                      : control.hovered ? theme.borderStrong : theme.border

        Behavior on color { ColorAnimation { duration: control.motionDur } }
        Behavior on border.color { ColorAnimation { duration: control.motionDur } }
    }

    // 上箭头（顶部半区）
    up.indicator: Item {
        x: control.mirrored ? 0 : control.width - width
        y: 0
        width: 22
        height: control.height / 2
        implicitWidth: 22
        implicitHeight: theme.inputHeight / 2

        Item {
            anchors.centerIn: parent
            width: 12; height: 8
            rotation: 180

            Rectangle {
                width: 7; height: 1.5; radius: 0.75; x: 0; y: 3; rotation: 45
                color: control.enabled
                       ? (control.up.pressed || control.up.hovered ? theme.accent : theme.textSecondary)
                       : theme.textDisabled
            }
            Rectangle {
                width: 7; height: 1.5; radius: 0.75; x: 4; y: 3; rotation: -45
                color: control.enabled
                       ? (control.up.pressed || control.up.hovered ? theme.accent : theme.textSecondary)
                       : theme.textDisabled
            }
        }
    }

    // 下箭头（底部半区）
    down.indicator: Item {
        x: control.mirrored ? 0 : control.width - width
        y: control.height / 2
        width: 22
        height: control.height / 2
        implicitWidth: 22
        implicitHeight: theme.inputHeight / 2

        Item {
            anchors.centerIn: parent
            width: 12; height: 8

            Rectangle {
                width: 7; height: 1.5; radius: 0.75; x: 0; y: 3; rotation: 45
                color: control.enabled
                       ? (control.down.pressed || control.down.hovered ? theme.accent : theme.textSecondary)
                       : theme.textDisabled
            }
            Rectangle {
                width: 7; height: 1.5; radius: 0.75; x: 4; y: 3; rotation: -45
                color: control.enabled
                       ? (control.down.pressed || control.down.hovered ? theme.accent : theme.textSecondary)
                       : theme.textDisabled
            }
        }
    }
}
