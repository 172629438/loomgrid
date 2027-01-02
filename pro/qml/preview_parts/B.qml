pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

Button {
    Accessible.name: String(text || "").replace(/&/g, "")
    property var host: null
    id: button

    property bool primary: false
    property bool quiet: false
    property bool selected: false
    property bool compactButton: false

    property string hint: ""
    property string displayText: text

    implicitWidth: Math.max(
        compactButton ? 28 : 32,
        contentItem.implicitWidth + leftPadding + rightPadding
    )

    implicitHeight: primary
        ? theme.primaryHeight
        : theme.controlHeight

    leftPadding: compactButton ? 5 : 12
    rightPadding: compactButton ? 5 : 12
    topPadding: 0
    bottomPadding: 0

    hoverEnabled: true
    focusPolicy: Qt.StrongFocus

    // host 由使用方在创建后注入（创建期瞬时为 null）——空值守卫，避免每次实例化刷 TypeError。
    font.pixelSize: compactButton
        ? (host ? host.px(theme.fCaption, 12) : theme.fCaption)
        : (host ? host.px(theme.fControl, 13) : theme.fControl)

    font.weight: primary ? Font.DemiBold : Font.Medium

    readonly property int motionDur: theme.motionOn
        ? (theme.motionHover || theme.dur1) : 0

    // 预览窗 30+ 个动作按钮共用：只改表面明度 + 文字下沉 1px，不缩放。

    ToolTip.visible: hovered && hint.length > 0
    ToolTip.text: hint
    ToolTip.delay: 450

    background: Rectangle {
        radius: theme.radiusCtl

        color: {
            if (!button.enabled)
                return button.quiet
                    ? theme.transparent
                    : theme.disabledBg

            // 主按钮由下方渐变层绘制（上亮下暗）；这里只负责其余变体。
            if (button.primary)
                return theme.transparent

            if (button.down)
                return theme.surfacePressed

            if (button.selected)
                return button.hovered
                    ? theme.selectionHover
                    : theme.selection

            if (button.hovered)
                return theme.surfaceHover

            return button.quiet
                ? theme.transparent
                : theme.surfaceRaised
        }

        border.width: button.primary || button.quiet ? 0 : 1

        border.color: {
            if (button.primary || button.quiet)
                return theme.transparent

            if (button.selected)
                return theme.accent

            return button.hovered
                ? theme.borderStrong
                : theme.border
        }

        Behavior on color {
            ColorAnimation { duration: button.motionDur }
        }

        Behavior on border.color {
            ColorAnimation { duration: button.motionDur }
        }

        // 主按钮材质：竖向强调色渐变 + 悬停提亮/按下压暗覆层。
        Rectangle {
            anchors.fill: parent
            radius: theme.radiusCtl
            visible: button.enabled && button.primary
            gradient: Gradient {
                GradientStop { position: 0.0; color: theme.accentTop }
                GradientStop { position: 1.0; color: theme.accentBottom }
            }

            Rectangle {
                anchors.fill: parent
                radius: theme.radiusCtl
                color: button.down ? theme.accentPressed : theme.accentHover
                opacity: button.down ? theme.accentPressAlpha
                       : button.hovered ? theme.accentHoverAlpha : 0

                Behavior on opacity {
                    NumberAnimation {
                        duration: button.motionDur
                        easing.type: Easing.OutCubic
                    }
                }
            }
        }

        // 顶部 1px 高光：主按钮用强调色亮光，次按钮用极淡的刻线。
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.leftMargin: theme.radiusCtl
            anchors.rightMargin: theme.radiusCtl
            height: 1
            color: button.primary ? theme.accentEdge : theme.edgeLight
            visible: button.enabled && !button.quiet
            opacity: button.primary ? (button.down ? 0.35 : 0.9)
                    : (button.down ? 0.25 : 0.85)

            Behavior on opacity {
                NumberAnimation { duration: button.motionDur }
            }
        }

        // 独立焦点环：2px 间隙 + 2px 描边，不挤压文字。
        Rectangle {
            anchors.fill: parent
            anchors.margins: -4
            visible: opacity > 0.01
            opacity: button.enabled && button.visualFocus ? 1 : 0
            radius: theme.radiusCtl + 4
            color: theme.transparent
            border.width: theme.focusRingWidth
            border.color: theme.focus

            Behavior on opacity {
                NumberAnimation {
                    duration: button.motionDur
                    easing.type: Easing.OutCubic
                }
            }
        }
    }

    contentItem: Text {
        text: button.displayText
        font: button.font

        color: !button.enabled
            ? theme.textDisabled
            : button.primary
              ? theme.onAccent
              : button.selected
                ? theme.accent
                : theme.textPrimary

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        elide: Text.ElideRight
        textFormat: Text.PlainText

        Behavior on color {
            ColorAnimation { duration: button.motionDur }
        }

        // 按下时文字随按钮下沉 1px。
        transform: Translate {
            y: button.enabled && button.down ? theme.pressShift : 0

            Behavior on y {
                NumberAnimation {
                    duration: button.motionDur
                    easing.type: Easing.OutCubic
                }
            }
        }
    }
}
