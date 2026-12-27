import QtQuick
import QtQuick.Controls

// Pro Max 统一按钮（对话框/面板共用的动作按钮）：
//   rest → hover（底色/描边过渡）→ press（0.985 缩放 + 文字下沉 1px）→ 回弹
//   focus-visible（2px focus 描边）· disabled（不降对比度到看不清）
// 与主窗 WorkButton 共用同一套 token；reduced-motion 时 duration 归 0。
Button {
    id: control

    property bool destructive: false

    readonly property int motionDur: theme.motionOn ? theme.dur1 : 0

    hoverEnabled: true
    padding: 0
    leftPadding: 14
    rightPadding: 14

    implicitHeight: highlighted ? theme.primaryHeight : theme.controlHeight
    implicitWidth: Math.ceil(contentItem.implicitWidth) + leftPadding + rightPadding

    font.pixelSize: theme.fControl
    font.weight: highlighted ? Font.DemiBold : Font.Normal

    // 按下：0.985 轻缩，松手 dur1 回弹（transform，不触发布局）。
    scale: enabled && down ? 0.985 : 1
    Behavior on scale {
        NumberAnimation {
            duration: control.motionDur
            easing.type: Easing.OutCubic
        }
    }

    background: Rectangle {
        radius: theme.radiusCtl

        color: {
            if (!control.enabled)
                return control.flat ? theme.transparent : theme.disabledBg

            if (control.highlighted) {
                if (control.down)
                    return theme.accentPressed
                if (control.hovered)
                    return theme.accentHover
                return theme.accent
            }

            if (control.down)
                return theme.surfacePressed

            if (control.hovered)
                return control.destructive ? theme.dangerBg : theme.surfaceHover

            return control.flat ? theme.transparent : theme.surfaceRaised
        }

        border.width: control.visualFocus
                      ? 2 : control.flat || control.highlighted ? 0 : 1

        border.color: control.visualFocus
                      ? theme.focus
                      : control.destructive && control.enabled
                        ? theme.danger
                        : control.hovered && control.enabled
                          ? theme.borderStrong : theme.border

        Behavior on color {
            ColorAnimation { duration: control.motionDur }
        }

        Behavior on border.color {
            ColorAnimation { duration: control.motionDur }
        }
    }

    contentItem: Text {
        text: control.text
        font: control.font
        textFormat: Text.PlainText

        color: !control.enabled
               ? theme.textDisabled
               : control.highlighted
                 ? theme.onAccent
                 : control.destructive
                   ? theme.danger : theme.textPrimary

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight

        transform: Translate {
            y: control.enabled && control.down ? theme.pressShift : 0

            Behavior on y {
                NumberAnimation {
                    duration: control.motionDur
                    easing.type: Easing.OutCubic
                }
            }
        }
    }
}
