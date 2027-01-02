import QtQuick
import QtQuick.Controls

// 统一复选框：几何对勾（不依赖图标字体）+ 三态 + 颜色过渡 + 焦点环。
// 保留 CheckBox 原生点击/键盘/三态逻辑，仅替换 indicator 与文字样式。
CheckBox {
    id: control

    // 无障碍：读屏名称/勾选态与原生文字保持同步。
    Accessible.name: text
    Accessible.checkable: true
    Accessible.checked: checked
    implicitHeight: theme.controlHeight
    padding: 0
    leftPadding: 0
    rightPadding: 0
    spacing: theme.sp2
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    font.pixelSize: theme.fControl

    readonly property bool hasMark: checkState !== Qt.Unchecked
    readonly property int motionDur: theme.motionOn
        ? (theme.motionHover || theme.dur1) : 0

    indicator: Rectangle {
        id: box

        implicitWidth: theme.checkBoxSize
        implicitHeight: theme.checkBoxSize
        x: control.leftPadding
        y: Math.round((control.height - height) / 2)
        radius: Math.min(4, theme.radiusCtl)

        color: {
            if (!control.enabled)
                return theme.disabledBg
            if (control.hasMark) {
                if (control.down)
                    return theme.accentPressed
                if (control.hovered)
                    return theme.accentHover
                return theme.accent
            }
            if (control.down)
                return theme.surfacePressed
            return theme.surfaceInput
        }

        border.width: 1
        border.color: {
            if (!control.enabled)
                return theme.border
            if (control.hasMark)
                return color
            if (control.hovered)
                return theme.accent
            return theme.borderStrong
        }

        Behavior on color { ColorAnimation { duration: control.motionDur } }
        Behavior on border.color { ColorAnimation { duration: control.motionDur } }

        Item {
            anchors.centerIn: parent
            width: 12
            height: 12
            visible: control.checkState === Qt.Checked

            Rectangle {
                x: 0.8; y: 5.9; width: 5.5; height: 1.8; radius: 0.9
                rotation: 45
                color: theme.onAccent
            }
            Rectangle {
                x: 3.4; y: 5.0; width: 8.5; height: 1.8; radius: 0.9
                rotation: -48
                color: theme.onAccent
            }
        }

        Rectangle {
            anchors.centerIn: parent
            width: 9; height: 2; radius: 1
            visible: control.checkState === Qt.PartiallyChecked
            color: theme.onAccent
        }

        // 焦点环画在复选框外 3px，键盘可见、鼠标点击不亮。
        Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: parent.radius + 3
            color: theme.transparent
            border.width: theme.focusRingWidth
            border.color: theme.focus
            visible: opacity > 0.01
            opacity: control.enabled && control.visualFocus ? 1 : 0

            Behavior on opacity {
                NumberAnimation { duration: control.motionDur; easing.type: Easing.OutCubic }
            }
        }
    }

    contentItem: Text {
        leftPadding: control.indicator
                     ? control.indicator.width + control.spacing : 0
        text: control.text
        font: control.font
        color: control.enabled ? theme.textPrimary : theme.textDisabled
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        textFormat: Text.PlainText
    }
}
