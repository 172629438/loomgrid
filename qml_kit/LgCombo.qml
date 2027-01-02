import QtQuick
import QtQuick.Controls

// 统一下拉框：圆角输入面 + 单折线箭头（几何绘制）+ 展开翻转 + 焦点描边。
// 保留 ComboBox 原生 popup/delegate/键盘选择逻辑。
ComboBox {
    id: control

    // 无障碍：没有外部标签时至少报出当前选中项。
    Accessible.name: displayText
    implicitHeight: theme.controlHeight
    font.pixelSize: theme.fControl
    hoverEnabled: true
    wheelEnabled: false
    focusPolicy: Qt.StrongFocus

    leftPadding: 10
    rightPadding: 28
    topPadding: 0
    bottomPadding: 0

    readonly property int motionDur: theme.motionOn
        ? (theme.motionHover || theme.dur1) : 0

    background: Rectangle {
        radius: theme.radiusCtl

        color: !control.enabled
               ? theme.disabledBg
               : control.popup.visible
                 ? theme.surfaceRaised
                 : control.hovered
                   ? theme.surfaceHover : theme.surfaceInput

        border.width: control.visualFocus ? 2 : 1
        border.color: !control.enabled
                      ? theme.border
                      : control.visualFocus
                        ? theme.focus
                        : control.popup.visible || control.hovered
                          ? theme.borderStrong : theme.border

        Behavior on color { ColorAnimation { duration: control.motionDur } }
        Behavior on border.color { ColorAnimation { duration: control.motionDur } }
    }

    contentItem: Text {
        text: control.displayText
        font: control.font
        color: control.enabled ? theme.textPrimary : theme.textDisabled
        verticalAlignment: Text.AlignVCenter
        horizontalAlignment: Text.AlignLeft
        elide: Text.ElideRight
        maximumLineCount: 1
        textFormat: Text.PlainText
    }

    // 几何折线（不依赖图标字体）；展开时整体翻转 180°，90–140ms。
    indicator: Item {
        id: arrow

        implicitWidth: 12
        implicitHeight: 8
        x: control.width - width - 9
        y: Math.round((control.height - height) / 2)
        rotation: control.popup.visible ? 180 : 0
        opacity: control.enabled ? 1 : 0.55

        Behavior on rotation {
            NumberAnimation {
                duration: control.enabled ? control.motionDur : 0
                easing.type: Easing.OutCubic
            }
        }

        Rectangle {
            width: 7; height: 1.5; radius: 0.75
            x: 0; y: 3; rotation: 45
            color: control.popup.visible || control.hovered
                   ? theme.accent : theme.textSecondary
        }
        Rectangle {
            width: 7; height: 1.5; radius: 0.75
            x: 4; y: 3; rotation: -45
            color: control.popup.visible || control.hovered
                   ? theme.accent : theme.textSecondary
        }
    }

    delegate: ItemDelegate {
        id: option

        required property int index

        width: ListView.view ? ListView.view.width : control.width
        implicitHeight: 30
        leftPadding: 12
        rightPadding: 12
        topPadding: 0
        bottomPadding: 0

        text: control.textAt(index)
        highlighted: control.highlightedIndex === index
        hoverEnabled: control.hoverEnabled
        font.pixelSize: theme.fControl
        font.weight: control.currentIndex === index ? Font.DemiBold : Font.Normal

        contentItem: Text {
            text: option.text
            font: option.font
            // 高亮底色 + 主文字（accent 在浅色选中底上不足 4.5:1，不用作小字色）。
            color: option.enabled ? theme.textPrimary : theme.textDisabled
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
            textFormat: Text.PlainText
        }

        background: Rectangle {
            radius: theme.radiusCtl
            color: option.highlighted ? theme.selection : theme.transparent
            Behavior on color {
                ColorAnimation { duration: theme.motionOn ? (theme.motionHover || theme.dur1) : 0 }
            }
        }
    }

    // 弹出列表：圆角浮层 + 主题化高亮（Basic 默认的高亮文字在深色主题下对比不足）。
    popup: Popup {
        id: popup

        y: control.height + 4
        width: control.width
        implicitHeight: Math.min(contentItem.implicitHeight + topPadding + bottomPadding, 320)
        padding: 4
        palette: control.palette
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent

        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: control.delegateModel
            currentIndex: control.highlightedIndex
            highlightMoveDuration: 0
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator { }
        }

        background: Rectangle {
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

}