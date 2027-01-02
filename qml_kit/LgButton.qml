import QtQuick
import QtQuick.Controls

// LoomGrid Pro / Pro Max 统一按钮（qml_kit 单一真源）：Fluent 四变体 × 三尺寸，六态齐备。
// 兼容两套调用：Pro 的 variant/size/busy/hoverActive；Pro Max 的 destructive + Button.highlighted/flat。
//   rest → hover（底色/描边过渡）→ press（表面压暗 + 内容下沉 1px）
//   focus-visible（2px 焦点环淡入）· disabled · busy（内嵌旋转指示）
// 动效只动 transform/opacity（合成器友好），reduced-motion 时 duration 归 0。
Button {
    id: b

    // 无障碍（读屏）：名称默认取按钮文案并去掉 & 助记符；忙碌时补状态描述；读屏「按压」等同点击。
    Accessible.name: String(text || "").replace(/&/g, "")
    Accessible.description: busy ? qsTr("处理中") : ""
    Accessible.onPressAction: if (enabled && !busy) b.clicked()
    // 兼容既有调用方。
    property string variant: "secondary"
    property string size: "lg"

    // 加载态：显示小圆弧并拒绝重复点击（调用方只改 busy，不用改逻辑）。
    property bool busy: false

    // Pro Max 侧既有写法（原 LgButton）：danger 变体 + 标准 Button.highlighted / flat。
    property bool destructive: false

    // 默认跟随真实指针状态；设计展示页可覆盖此绑定以预览悬停态。
    property bool hoverActive: hovered

    readonly property bool isPrimary: variant === "primary" || highlighted
    readonly property bool isGhost: variant === "ghost" || flat
    readonly property bool isDanger: variant === "danger" || destructive

    readonly property bool isSmall: size === "sm" || size === "md"

    readonly property int preferredHeight: isSmall
                                          ? theme.ctlSm2
                                          : isPrimary
                                            ? theme.primaryHeight
                                            : theme.controlHeight

    readonly property int motionDur: theme.motionOn
        ? (theme.motionHover || theme.dur1) : 0

    hoverEnabled: true
    focusPolicy: Qt.StrongFocus

    // 按下不缩放整颗按钮：保持 13px 字体锐利，只改表面明度并让内容下沉 1px。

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

            // 主按钮由下方渐变层绘制（上亮下暗）；这里只负责其余变体。
            if (b.isPrimary)
                return theme.transparent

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

        // 主按钮材质：竖向强调色渐变 + 悬停提亮/按下压暗覆层。
        Rectangle {
            id: primaryFill
            anchors.fill: parent
            radius: theme.radiusCtl
            visible: b.enabled && b.isPrimary
            gradient: Gradient {
                GradientStop { position: 0.0; color: theme.accentTop }
                GradientStop { position: 1.0; color: theme.accentBottom }
            }

            Rectangle {
                anchors.fill: parent
                radius: theme.radiusCtl
                color: b.down ? theme.accentPressed : theme.accentHover
                opacity: b.down ? theme.accentPressAlpha
                       : b.hoverActive ? theme.accentHoverAlpha : 0

                Behavior on opacity {
                    NumberAnimation {
                        duration: b.motionDur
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
            color: b.isPrimary ? theme.accentEdge : theme.edgeLight
            visible: b.enabled && !b.isGhost && !b.isDanger
            opacity: b.isPrimary ? (b.down ? 0.35 : 0.9)
                    : (b.down ? 0.25 : 0.85)

            Behavior on opacity {
                NumberAnimation { duration: b.motionDur }
            }
        }

        // 外扩 4px = 2px 间隙 + 2px 描边；焦点环画在按钮材质之上。
        Rectangle {
            anchors.fill: parent
            anchors.margins: -4

            visible: opacity > 0.01
            opacity: b.enabled && b.visualFocus ? 1 : 0

            // 外扩 4px = 2px 间隙 + 2px 描边：主按钮（黄铜）上的焦点环也能看清。
            radius: theme.radiusCtl + 4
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
