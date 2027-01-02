import QtQuick
import QtQuick.Controls

// 统一单选按钮：圆形描边 + 选中圆点 + 焦点环，保留 RadioButton 原生键盘/互斥逻辑。
RadioButton {
    id: control

    // 无障碍：读屏名称/选中态与原生文字保持同步。
    Accessible.name: text
    Accessible.checkable: true
    Accessible.checked: checked
    implicitHeight: theme.controlHeight
    padding: 0
    leftPadding: 0
    rightPadding: 0
    spacing: theme.sp2
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    font.pixelSize: theme.fControl

    readonly property int motionDur: theme.motionOn
        ? (theme.motionHover || theme.dur1) : 0

    indicator: Rectangle {
        id: ring

        implicitWidth: theme.checkBoxSize
        implicitHeight: theme.checkBoxSize
        x: control.leftPadding
        y: Math.round((control.height - height) / 2)
        radius: width / 2

        color: control.enabled ? theme.surfaceInput : theme.disabledBg
        border.width: control.checked ? 0 : 1
        border.color: !control.enabled ? theme.border
                      : control.hovered || control.visualFocus
                        ? theme.accent : theme.borderStrong

        Rectangle {
            anchors.centerIn: parent
            width: Math.round(parent.width * 0.47)
            height: width
            radius: width / 2
            visible: control.checked
            color: control.enabled ? theme.accent : theme.textDisabled
        }

        Behavior on border.color { ColorAnimation { duration: control.motionDur } }

        Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: parent.radius + 3
            color: theme.transparent
            border.width: theme.focusRingWidth
            border.color: theme.focus
            visible: opacity > 0.01
            opacity: control.enabled && control.visualFocus ? 1 : 0

            Behavior on opacity {
                NumberAnimation { duration: control.motionDur; easing.type: Easing.OutCubic }
            }
        }
    }

    contentItem: Text {
        leftPadding: control.indicator
                     ? control.indicator.width + control.spacing : 0
        text: control.text
        font: control.font
        color: control.enabled ? theme.textPrimary : theme.textDisabled
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        textFormat: Text.PlainText
    }
}
