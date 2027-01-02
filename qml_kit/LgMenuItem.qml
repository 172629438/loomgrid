import QtQuick
import QtQuick.Controls

// 统一菜单条目：圆角悬停底 + 几何对勾（可勾选项）+ 子菜单箭头沿用模板。
MenuItem {
    id: control

    // 无障碍：菜单项名称（去 & 助记符）。
    Accessible.name: String(text || "").replace(/&/g, "")
    implicitHeight: 30
    leftPadding: 10
    rightPadding: 12
    topPadding: 0
    bottomPadding: 0
    spacing: 6
    font.pixelSize: theme.fControl
    hoverEnabled: true

    indicator: Item {
        x: control.leftPadding
        y: Math.round((control.height - height) / 2)
        width: 12
        height: 12
        visible: control.checkable
        opacity: control.checked ? 1 : 0

        Rectangle {
            width: 5.5; height: 1.8; radius: 0.9
            x: 0.8; y: 5.9; rotation: 45
            color: theme.accent
        }
        Rectangle {
            width: 8.5; height: 1.8; radius: 0.9
            x: 3.4; y: 5.0; rotation: -48
            color: theme.accent
        }
    }

    contentItem: Text {
        leftPadding: !control.mirrored && control.checkable && control.indicator
                     ? control.indicator.width + control.spacing : 0
        rightPadding: !control.mirrored && control.subMenu && control.arrow
                      ? control.arrow.width + control.spacing : 0
        text: control.text
        font: control.font
        color: control.enabled ? theme.textPrimary : theme.textDisabled
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        textFormat: Text.PlainText
    }

    background: Rectangle {
        radius: theme.radiusCtl
        color: !control.enabled
               ? theme.transparent
               : control.down
                 ? theme.surfacePressed
                 : control.highlighted ? theme.surfaceHover : theme.transparent

        Behavior on color {
            ColorAnimation { duration: theme.motionOn ? (theme.motionHover || theme.dur1) : 0 }
        }
    }
}
