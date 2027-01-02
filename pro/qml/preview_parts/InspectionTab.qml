pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

TabButton {
    Accessible.name: String(text || "").replace(/&/g, "")
    property var host: null
    id: inspectionTab

    implicitHeight: 35

    leftPadding: 12
    rightPadding: 12

    hoverEnabled: true

    font.pixelSize: host.px(theme.fControl, 13)
    font.weight: checked ? Font.DemiBold : Font.Normal

    background: Rectangle {
        color: inspectionTab.hovered
            ? theme.surfaceHover
            : theme.transparent

        Behavior on color {
            ColorAnimation { duration: theme.motionOn ? theme.dur1 : 0 }
        }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            anchors.leftMargin: 10
            anchors.rightMargin: 10

            height: theme.indicatorHeight
            radius: theme.indicatorRadius

            // 选中下划线：从中间向两侧展开 + 淡入，不再硬切。
            visible: opacity > 0.01
            opacity: inspectionTab.checked ? 1 : 0
            scale: inspectionTab.checked ? 1 : 0.6
            transformOrigin: Item.Bottom

            color: theme.accentTop

            Behavior on opacity {
                NumberAnimation { duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0; easing.type: Easing.OutCubic }
            }

            Behavior on scale {
                NumberAnimation { duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0; easing.type: Easing.OutCubic }
            }
        }

        Rectangle {
            anchors.fill: parent
            anchors.margins: 2

            visible: inspectionTab.visualFocus

            color: theme.transparent
            radius: theme.radiusCtl

            border.width: 1
            border.color: theme.focus
        }
    }

    contentItem: Text {
        text: inspectionTab.text
        font: inspectionTab.font

        color: inspectionTab.checked
            ? theme.accent
            : theme.textSecondary

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
}
