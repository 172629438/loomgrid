import QtQuick
import QtQuick.Controls

// 统一按钮（从 Main.qml 的内联 component 提出来，供 Main / PreviewDialog / ExportConfirmDialog 共用）
Button {
    id: b
    property string variant: "secondary"
    // 2026-12-26 GPT 看图：按钮分三档（sm 26 / md 28 / lg 32）；默认不变（lg，同原来 32）
    property string size: "lg"
    height: size === "sm" ? theme.ctlXs
          : size === "md" ? theme.ctlSm2
          : theme.ctlSm
    leftPadding: 14
    rightPadding: 14
    font.pixelSize: theme.fs3
    font.weight: Font.DemiBold
    background: Rectangle {
        radius: theme.rad2
        color: b.variant === "primary" ? theme.accent
             : b.variant === "danger" ? theme.danger
             : theme.bgRaised
        border.width: 1
        border.color: b.variant === "primary" ? theme.accent
                    : b.variant === "danger" ? theme.danger
                    : (b.hovered ? theme.accent : theme.lineSubtle)
        opacity: b.enabled ? 1.0 : 0.45
        // 2026-12-26 UI 审查 · 交互打磨：hover / 禁用态用 token 时长淡入淡出
        // （dur1=120ms），不用瞬时跳变；按下用 scale 0.97 给一点手感（同 FilePanel runButton）。
        Behavior on color { ColorAnimation { duration: theme.dur1 } }
        Behavior on border.color { ColorAnimation { duration: theme.dur1 } }
        Behavior on opacity { NumberAnimation { duration: theme.dur1 } }
    }
    scale: b.down ? 0.97 : 1.0
    Behavior on scale { NumberAnimation { duration: theme.dur1 } }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    contentItem: Text {
        text: b.text
        font: b.font
        color: b.variant === "primary" ? theme.accentInk
             : b.variant === "danger" ? "#FFFFFF"
             : theme.textPrimary
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
}
