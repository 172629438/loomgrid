import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Dialogs as Native
import "../motion" as Fx
import "../../../qml_kit"


Button {
    Accessible.name: String(text || "").replace(/&/g, "")
id: control

property bool destructive: false
property bool primary: false

readonly property int motionDur: theme.motionOn
    ? (theme.motionHover || theme.dur1) : 0

hoverEnabled: true
focusPolicy: Qt.StrongFocus
padding: 0

leftPadding: primary ? 22 : flat ? 10 : 14
rightPadding: leftPadding

implicitHeight: primary ? theme.primaryHeight : theme.controlHeight
implicitWidth: Math.ceil(contentItem.implicitWidth)
               + leftPadding + rightPadding

font.pixelSize: theme.fControl
font.weight: primary ? Font.DemiBold : Font.Normal

// 按压只改表面明度 + 文字下沉 1px；整按钮缩放会让 13px 文字发糊。

background: Rectangle {
    radius: theme.radiusCtl

    color: {
        if (!control.enabled)
            return control.flat ? theme.transparent : theme.disabledBg

        // 主按钮由下方渐变层绘制（上亮下暗）；这里只负责其余变体。
        if (control.primary)
            return theme.transparent

        if (control.down)
            return theme.surfacePressed

        if (control.hovered)
            return control.destructive
                    ? theme.dangerBg : theme.surfaceHover

        return control.flat ? theme.transparent : theme.surfaceRaised
    }

    border.width: control.flat || control.primary ? 0 : 1

    border.color: control.destructive && control.enabled
                    ? theme.danger : control.hovered && control.enabled
                      ? theme.borderStrong : theme.border

    // 主按钮材质：竖向强调色渐变 + 悬停提亮/按下压暗覆层。
    Rectangle {
        anchors.fill: parent
        radius: theme.radiusCtl
        visible: control.enabled && control.primary
        gradient: Gradient {
            GradientStop { position: 0.0; color: theme.accentTop }
            GradientStop { position: 1.0; color: theme.accentBottom }
        }

        Rectangle {
            anchors.fill: parent
            radius: theme.radiusCtl
            color: control.down ? theme.accentPressed : theme.accentHover
            opacity: control.down ? theme.accentPressAlpha
                   : control.hovered ? theme.accentHoverAlpha : 0

            Behavior on opacity {
                NumberAnimation {
                    duration: control.motionDur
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
        color: control.primary ? theme.accentEdge : theme.edgeLight
        visible: control.enabled && !control.flat && !control.destructive
        opacity: control.primary ? (control.down ? 0.35 : 0.9)
                : (control.down ? 0.25 : 0.85)

        Behavior on opacity {
            NumberAnimation { duration: control.motionDur }
        }
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: -4
        visible: opacity > 0.01
        opacity: control.enabled && control.visualFocus ? 1 : 0
        radius: theme.radiusCtl + 4
        color: theme.transparent
        border.width: theme.focusRingWidth
        border.color: theme.focus

        Behavior on opacity {
            NumberAnimation {
                duration: control.motionDur
                easing.type: Easing.OutCubic
            }
        }
    }

    Behavior on color {
        ColorAnimation { duration: control.motionDur }
    }

    Behavior on border.color {
        ColorAnimation { duration: control.motionDur }
    }
}

contentItem: Text {
    text: control.text
    font: control.font
    textFormat: Text.PlainText

    color: !control.enabled
           ? theme.textDisabled
           : control.primary
             ? theme.onAccent
             : control.destructive
               ? theme.danger : theme.textPrimary

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
    wrapMode: Text.NoWrap

    // 按下时文字随按钮下沉 1px，松手回弹。
    transform: Translate {
        y: control.enabled && control.down ? theme.pressShift : 0

        Behavior on y {
            NumberAnimation {
                duration: control.motionDur
                easing.type: Easing.OutCubic
            }
        }
    }
}
    }
