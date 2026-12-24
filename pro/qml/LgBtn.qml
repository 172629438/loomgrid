import QtQuick
import QtQuick.Controls

// 统一按钮（从 Main.qml 的内联 component 提出来，供 Main / PreviewDialog / ExportConfirmDialog 共用）
Button {
    id: b
    property string variant: "secondary"
    height: 32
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
    }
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
