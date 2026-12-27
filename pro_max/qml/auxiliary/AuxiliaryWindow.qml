import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts
import ".."

Window {
    id: root

    required property var api
    required property var skin
    required property string dialogKind

    property int contentPadding: theme.sp5

    signal starting(var snapshot)

    // 窗口进退场（内容淡入 + 0.985→1 / 淡出 150ms 后 hide）。
    LgWindowFade {
        id: windowFade

        target: root.contentItem
        inDuration: 220
        outDuration: 150
    }

    Connections {
        target: windowFade

        function onFinished() {
            if (root.visible)
                root.hide()
        }
    }

    visible: false

    modality: Qt.WindowModal

    flags: Qt.Dialog
           | Qt.WindowTitleHint
           | Qt.WindowCloseButtonHint

    color: theme.bg

    palette.window: theme.bg
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.alternateBase: theme.surfaceSubtle
    palette.text: theme.textPrimary
    palette.button: theme.surface
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.accent: theme.accent
    palette.mid: theme.border
    palette.midlight: theme.borderSubtle
    palette.light: theme.surfaceRaised
    palette.dark: theme.borderStrong
    palette.placeholderText: theme.textTertiary

    palette.disabled.windowText: theme.textDisabled
    palette.disabled.text: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.base: theme.disabledBg
    palette.disabled.button: theme.disabledBg

    // 辅助窗共用的 Fluent 面板。
    component Panel: Rectangle {
        color: theme.surface
        radius: theme.radiusPanel

        border.width: 1
        border.color: theme.border
    }

    // 面板内部及底部操作区分隔线。
    component Divider: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1

        implicitHeight: 1

        color: theme.borderSubtle
    }

    // 保留标准 Button 的交互、键盘及无障碍语义。
    component ActionButton: Button {
        id: actionControl

        property bool destructive: false

        implicitWidth: Math.max(
            88,
            implicitContentWidth + leftPadding + rightPadding
        )

        implicitHeight: highlighted
                        ? theme.primaryHeight
                        : theme.controlHeight

        Layout.minimumHeight: implicitHeight

        leftPadding: theme.sp4
        rightPadding: theme.sp4
        topPadding: 0
        bottomPadding: 0

        hoverEnabled: true

        readonly property int motionDur: theme.motionOn ? theme.dur1 : 0

        // 按下：0.985 轻缩，松手回弹。
        scale: enabled && down ? 0.985 : 1
        Behavior on scale {
            NumberAnimation {
                duration: actionControl.motionDur
                easing.type: Easing.OutCubic
            }
        }

        font.pixelSize: theme.fControl
        font.weight: highlighted ? Font.DemiBold : Font.Normal

        contentItem: Text {
            text: actionControl.text
            font: actionControl.font

            color: {
                if (!actionControl.enabled)
                    return theme.textDisabled

                if (actionControl.highlighted)
                    return theme.onAccent

                if (actionControl.destructive)
                    return theme.danger

                return theme.textPrimary
            }

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight

            // 按下时文字随按钮下沉 1px。
            transform: Translate {
                y: actionControl.enabled && actionControl.down ? theme.pressShift : 0

                Behavior on y {
                    NumberAnimation {
                        duration: actionControl.motionDur
                        easing.type: Easing.OutCubic
                    }
                }
            }
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!actionControl.enabled)
                    return theme.disabledBg

                if (actionControl.highlighted) {
                    if (actionControl.down)
                        return theme.accentPressed

                    if (actionControl.hovered)
                        return theme.accentHover

                    return theme.accent
                }

                if (actionControl.down)
                    return theme.surfacePressed

                if (actionControl.hovered) {
                    return actionControl.destructive
                           ? theme.dangerBg
                           : theme.surfaceHover
                }

                return theme.surfaceRaised
            }

            border.width: actionControl.visualFocus ? 2 : 1

            border.color: {
                if (!actionControl.enabled)
                    return theme.borderSubtle

                if (actionControl.visualFocus)
                    return theme.focus

                if (actionControl.highlighted)
                    return theme.transparent

                if (actionControl.destructive && actionControl.hovered)
                    return theme.danger

                return actionControl.hovered
                       ? theme.borderStrong
                       : theme.border
            }

            Behavior on color {
                ColorAnimation { duration: actionControl.motionDur }
            }

            Behavior on border.color {
                ColorAnimation { duration: actionControl.motionDur }
            }

            Rectangle {
                anchors.fill: parent
                anchors.margins: 2

                visible: actionControl.visualFocus
                         && actionControl.highlighted

                radius: Math.max(0, theme.radiusCtl - 2)
                color: theme.transparent

                border.width: 1
                border.color: theme.onAccent
            }
        }
    }

    // 使用 Basic 原生下拉指示器和弹出列表，仅重绘输入框外观。
    component FieldCombo: ComboBox {
        id: fieldControl

        implicitHeight: theme.inputHeight

        Layout.minimumHeight: theme.inputHeight

        hoverEnabled: true

        padding: theme.sp2
        leftPadding: theme.sp3
        rightPadding: indicator.width + theme.sp3 * 2

        font.pixelSize: theme.fControl

        palette.button: theme.surfaceInput
        palette.buttonText: theme.textPrimary
        palette.base: theme.surfaceInput
        palette.text: theme.textPrimary
        palette.window: theme.surfaceRaised
        palette.windowText: theme.textPrimary
        palette.highlight: theme.accent
        palette.highlightedText: theme.onAccent

        palette.disabled.button: theme.disabledBg
        palette.disabled.buttonText: theme.textDisabled
        palette.disabled.text: theme.textDisabled

        contentItem: Text {
            text: fieldControl.displayText
            font: fieldControl.font

            color: fieldControl.enabled
                   ? theme.textPrimary
                   : theme.textDisabled

            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignLeft

            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!fieldControl.enabled)
                    return theme.disabledBg

                if (fieldControl.down)
                    return theme.surfacePressed

                if (fieldControl.hovered)
                    return theme.surfaceHover

                return theme.surfaceInput
            }

            border.width: fieldControl.visualFocus ? 2 : 1

            border.color: {
                if (!fieldControl.enabled)
                    return theme.borderSubtle

                if (fieldControl.visualFocus || fieldControl.down)
                    return theme.focus

                return fieldControl.hovered
                       ? theme.borderStrong
                       : theme.border
            }
        }
    }

    function centerOnOwner() {
        const owner = root.transientParent

        if (!owner)
            return

        root.x = Math.round(owner.x + (owner.width - root.width) / 2)
        root.y = Math.round(owner.y + (owner.height - root.height) / 2)
    }

    function notify(titleText, messageText) {
        noticePopup.heading = titleText
        noticePopup.message = messageText
        noticePopup.confirmAction = null
        noticePopup.open()
    }

    function ask(titleText, messageText, callback) {
        noticePopup.heading = titleText
        noticePopup.message = messageText
        noticePopup.confirmAction = callback
        noticePopup.open()
    }

    function cancelDialog() {
        if (root.api)
            root.api.cancel(root.dialogKind)
    }

    onClosing: function(close) {
        root.cancelDialog()
    }

    Shortcut {
        sequence: "Escape"

        enabled: root.visible && !noticePopup.visible

        onActivated: root.cancelDialog()
    }

    Connections {
        target: root.api

        function onOpened(kind, snapshot) {
            if (kind !== root.dialogKind)
                return

            root.starting(snapshot)
            root.centerOnOwner()
            root.show()
            root.raise()
            root.requestActivate()
            windowFade.enter()

            if (snapshot.grid && snapshot.grid.warning) {
                root.notify("警告", snapshot.grid.warning)
            }
        }

        function onDismissed(kind) {
            if (kind !== root.dialogKind)
                return

            noticePopup.close()

            if (theme.motionOn && root.visible)
                windowFade.leave()
            else
                root.hide()
        }
    }

    Popup {
        id: noticePopup

        property string heading: ""
        property string message: ""
        property var confirmAction: null

        parent: root.contentItem

        modal: true
        focus: true

        width: Math.min(
            root.width - root.contentPadding * 2,
            430
        )

        x: Math.round((root.width - width) / 2)
        y: Math.round((root.height - height) / 2)

        padding: theme.sp5

        closePolicy: Popup.CloseOnEscape

        background: Rectangle {
            radius: theme.radiusPanel

            color: theme.surfaceRaised

            border.width: 1
            border.color: theme.borderStrong
        }

        contentItem: ColumnLayout {
            spacing: theme.sp4

            Label {
                Layout.fillWidth: true

                text: noticePopup.heading
                color: theme.textPrimary

                font.pixelSize: theme.fDialogTitle
                font.weight: Font.DemiBold

                wrapMode: Text.WordWrap
            }

            ScrollView {
                id: messageScroll

                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.preferredHeight: Math.min(
                    messageLabel.implicitHeight,
                    Math.floor(root.height * 0.48)
                )

                clip: true

                rightPadding: effectiveScrollBarWidth

                contentWidth: availableWidth
                contentHeight: messageLabel.implicitHeight

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                Label {
                    id: messageLabel

                    width: messageScroll.availableWidth

                    text: noticePopup.message
                    color: theme.textSecondary

                    font.pixelSize: theme.fBody

                    wrapMode: Text.Wrap
                }
            }

            Divider {}

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp2

                Item {
                    Layout.fillWidth: true
                }

                ActionButton {
                    Layout.minimumWidth: 88

                    visible: noticePopup.confirmAction !== null

                    text: "取消"

                    onClicked: noticePopup.close()
                }

                ActionButton {
                    Layout.minimumWidth: 88

                    text: "确定"

                    highlighted: true

                    onClicked: {
                        const action = noticePopup.confirmAction

                        noticePopup.close()

                        if (action)
                            action()
                    }
                }
            }
        }
    }
}
