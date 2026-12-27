import QtQuick
import QtQuick.Controls

Button {
    id: b

    // 兼容既有调用方。
    property string variant: "secondary"
    property string size: "lg"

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

    hoverEnabled: true
    focusPolicy: Qt.StrongFocus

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
            if (!b.enabled) {
                return b.isGhost
                    ? theme.transparent
                    : theme.disabledBg
            }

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

            if (b.isDanger && b.down)
                return theme.danger

            return theme.border
        }

        Behavior on color {
            ColorAnimation {
                duration: theme.dur1
            }
        }

        Behavior on border.color {
            ColorAnimation {
                duration: theme.dur1
            }
        }

        // 外扩 2px，避免焦点框侵占按钮内部空间。
        Rectangle {
            anchors.fill: parent
            anchors.margins: -2

            visible: b.enabled && b.visualFocus

            radius: theme.radiusCtl + 2
            color: theme.transparent

            border.width: 2
            border.color: theme.focus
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

        Behavior on color {
            ColorAnimation {
                duration: theme.dur1
            }
        }
    }

    HoverHandler {
        enabled: b.enabled
        cursorShape: Qt.PointingHandCursor
    }
}
