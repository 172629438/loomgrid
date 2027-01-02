import QtQuick
import QtQuick.Controls

// 统一滑块：4px 轨道 + 填充段 + 圆点把手，不使用默认系统皮肤。
Slider {
    id: control

    // 无障碍：读屏名称带上当前数值（value 可能是小数）。
    Accessible.name: qsTr("滑块 ") + String(Math.round(value * 100) / 100)
    implicitHeight: 28
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus

    readonly property int motionDur: theme.motionOn
        ? (theme.motionHover || theme.dur1) : 0

    background: Rectangle {
        x: control.leftPadding
        y: control.topPadding + (control.availableHeight - height) / 2
        width: control.availableWidth
        height: 4
        radius: 2
        color: theme.borderSubtle

        Rectangle {
            width: control.visualPosition * parent.width
            height: parent.height
            radius: parent.radius
            color: control.enabled ? theme.accent : theme.textDisabled

            Behavior on color { ColorAnimation { duration: control.motionDur } }
        }
    }

    handle: Rectangle {
        x: control.leftPadding
           + control.visualPosition * (control.availableWidth - width)
        y: control.topPadding + (control.availableHeight - height) / 2
        implicitWidth: 14
        implicitHeight: 14
        width: 14
        height: 14
        radius: width / 2
        color: theme.surfaceRaised
        border.width: 2
        border.color: control.enabled
                      ? (control.pressed || control.hovered ? theme.accentHover : theme.accent)
                      : theme.border

        Behavior on border.color { ColorAnimation { duration: control.motionDur } }
    }
}
