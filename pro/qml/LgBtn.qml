import QtQuick
import QtQuick.Controls

// LoomGrid Pro 统一按钮：Fluent 四变体 × 三尺寸，六态齐备。
//   rest → hover（底色/描边过渡）→ press（下沉 1px + 缩放 0.985）→ 松手回弹
//   focus-visible（2px 焦点环淡入）· disabled · busy（内嵌旋转指示）
// 动效只动 transform/opacity（合成器友好），reduced-motion 时 duration 归 0。
Button {
    id: b

    // 兼容既有调用方。
    property string variant: "secondary"
    property string size: "lg"

    // 加载态：显示小圆弧并拒绝重复点击（调用方只改 busy，不用改逻辑）。
    property bool busy: false

    // 默认跟随真实指针状态；设计展示页可覆盖此绑定以预览悬停态。
    property bool hoverActive: hovered

    readonly property bool isPrimary: variant === "primary"
    readonly property bool isGhost: variant === "ghost"
    readonly property bool isDanger: variant === "danger"

    readonly property bool isSmall: size === "sm" || size === "md"

    readonly property int preferredHeight: isSmall
                                          ? theme.ctlSm2
                                          : isPrimary
                                            ? theme.primaryHeight
                                            : theme.controlHeight

    readonly property int motionDur: theme.motionOn ? theme.dur1 : 0

    hoverEnabled: true
    focusPolicy: Qt.StrongFocus

    // 按下：整体 0.985 轻缩，松手 dur1 回弹（不触发布局）。
    scale: enabled && down ? 0.985 : 1

    Behavior on scale {
        NumberAnimation {
            duration: b.motionDur
            easing.type: Easing.OutCubic
        }
    }

    implicitHeight: preferredHeight
    implicitWidth: Math.max(
        isGhost ? 0 : 64,
        Math.ceil(contentItem.implicitWidth) + leftPadding + rightPadding
    )

    leftPadding: isGhost ? 10 : 14
    rightPadding: isGhost ? 10 : 14
    topPadding: 0
    bottomPadding: 0

    leftInset: 0
    rightInset: 0
    topInset: 0
    bottomInset: 0

    font.pixelSize: theme.fControl
    font.weight: isPrimary ? Font.DemiBold : Font.Normal

    background: Rectangle {
        id: fill

        implicitHeight: b.preferredHeight

        radius: theme.radiusCtl

        color: {
            if (!b.enabled)
                return b.isGhost
                    ? theme.transparent
                    : theme.disabledBg

            if (b.isPrimary) {
                if (b.down)
                    return theme.accentPressed

                if (b.hoverActive)
                    return theme.accentHover

                return theme.accent
            }

            if (b.isDanger) {
                if (b.down || b.hoverActive)
                    return theme.dangerBg

                return theme.transparent
            }

            if (b.down)
                return theme.surfacePressed

            if (b.hoverActive)
                return theme.surfaceHover

            return b.isGhost
                ? theme.transparent
                : theme.surface
        }

        border.width: b.isPrimary || b.isGhost ? 0 : 1

        border.color: {
            if (b.isPrimary || b.isGhost)
                return theme.transparent

            if (!b.enabled)
                return theme.borderSubtle

            if (b.isDanger && (b.down || b.hoverActive))
                return theme.danger

            if (b.hoverActive)
                return theme.borderStrong

            return theme.border
        }

        Behavior on color {
            ColorAnimation {
                duration: b.motionDur
            }
        }

        Behavior on border.color {
            ColorAnimation {
                duration: b.motionDur
            }
        }

        // 外扩 2px，避免焦点框侵占按钮内部空间；淡入而非忽然出现。
        Rectangle {
            anchors.fill: parent
            anchors.margins: -2

            visible: opacity > 0.01
            opacity: b.enabled && b.visualFocus ? 1 : 0

            radius: theme.radiusCtl + 2
            color: theme.transparent

            border.width: theme.focusRingWidth
            border.color: theme.focus

            Behavior on opacity {
                NumberAnimation {
                    duration: b.motionDur
                    easing.type: Easing.OutCubic
                }
            }
        }
    }

    contentItem: Text {
        text: b.text
        font: b.font

        color: {
            if (!b.enabled)
                return theme.textDisabled

            if (b.isPrimary)
                return theme.onAccent

            if (b.isDanger)
                return theme.danger

            return theme.textPrimary
        }

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        textFormat: Text.PlainText
        wrapMode: Text.NoWrap
        elide: Text.ElideRight

        // busy：文字让位给居中圆弧（淡出，不抖动）。
        opacity: b.busy ? 0 : 1
        Behavior on opacity { NumberAnimation { duration: b.motionDur } }

        // 按下时文字随按钮下沉 1px（松手回弹）。
        transform: Translate {
            y: b.enabled && b.down ? theme.pressShift : 0

            Behavior on y {
                NumberAnimation {
                    duration: b.motionDur
                    easing.type: Easing.OutCubic
                }
            }
        }

        Behavior on color {
            ColorAnimation {
                duration: b.motionDur
            }
        }
    }

    // 加载态：文字右侧一枚 12px 圆弧（只在 busy 时出现）。
    Rectangle {
        id: busyRing

        parent: b
        anchors.centerIn: parent

        width: 12
        height: 12
        radius: 6

        visible: b.busy
        color: theme.transparent
        border.width: 2
        border.color: b.isPrimary ? theme.onAccent : theme.accent
        opacity: 0.85

        transformOrigin: Item.Center

        RotationAnimator {
            target: busyRing
            from: 0
            to: 360
            duration: 900
            loops: Animation.Infinite
            running: busyRing.visible && theme.motionOn
        }
    }

    HoverHandler {
        enabled: b.enabled
        cursorShape: Qt.PointingHandCursor
    }
}
