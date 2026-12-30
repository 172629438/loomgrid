import QtQuick
import QtQuick.Controls

// 统一菜单容器：圆角浮层 + 1px 描边 + 顶边受光；条目样式由 LgMenuItem 提供。
Menu {
    id: control

    overlap: 1
    padding: 5
    topPadding: 5
    bottomPadding: 5

    // 毛玻璃浮层（无取景模糊的菜单用玻璃渐变 + 亮边 + 顶边高光，避免半透明透出文字）。
    background: Rectangle {
        implicitWidth: 190
        implicitHeight: 36
        radius: theme.radiusMenu
        gradient: Gradient {
            GradientStop { position: 0.0; color: theme.glassPaneTop }
            GradientStop { position: 1.0; color: theme.glassPaneBottom }
        }
        border.width: 1
        border.color: theme.glassBorder

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.leftMargin: parent.radius
            anchors.rightMargin: parent.radius
            height: 1
            color: theme.glassHighlight
            opacity: 0.9
        }
    }
}
