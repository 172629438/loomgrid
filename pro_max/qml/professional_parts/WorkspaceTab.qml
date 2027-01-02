import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

TabButton {
    Accessible.name: String(text || "").replace(/&/g, "")
    id: tab

    property bool completed: false
    property bool secondary: false

    implicitHeight: secondary ? theme.tabHeight : 44

    leftPadding: secondary ? 14 : 17
    rightPadding: secondary ? 14 : 17

    hoverEnabled: true

    contentItem: Row {
        spacing: 6

        Text {
            anchors.verticalCenter: parent.verticalCenter

            text: tab.text

            color: tab.checked
                   ? theme.accent
                   : theme.textSecondary

            font.pixelSize: theme.fControl

            font.weight: tab.checked
                         ? Font.DemiBold
                         : Font.Normal

            Behavior on color {
                ColorAnimation {
                    duration: theme.motionOn ? (theme.motionHover || theme.dur1) : 0
                }
            }

            textFormat: Text.PlainText
            verticalAlignment: Text.AlignVCenter
        }

        Rectangle {
            anchors.verticalCenter: parent.verticalCenter

            visible: tab.completed && !tab.secondary

            width: 5
            height: 5

            radius: 3
            color: theme.ok
        }
    }

    background: Rectangle {
        color: tab.down
               ? theme.surfacePressed
               : tab.hovered
                 ? theme.surfaceHover
                 : theme.transparent

        Behavior on color {
            ColorAnimation {
                duration: theme.motionOn ? (theme.motionHover || theme.dur1) : 0
            }
        }

        border.width: tab.visualFocus ? 1 : 0
        border.color: theme.focus

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            anchors.leftMargin: 14
            anchors.rightMargin: 14

            height: theme.indicatorHeight
            radius: theme.indicatorRadius

            visible: opacity > 0.01
            opacity: tab.checked ? 1 : 0
            scale: tab.checked ? 1 : 0.6
            transformOrigin: Item.Bottom
            color: theme.accentTop

            Behavior on opacity {
                NumberAnimation {
                    duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                    easing.type: Easing.OutCubic
                }
            }

            Behavior on scale {
                NumberAnimation {
                    duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                    easing.type: Easing.OutCubic
                }
            }
        }
    }
}
