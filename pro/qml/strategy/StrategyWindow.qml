import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

ApplicationWindow {
    id: shell

    property string geometryKey: ""
    property bool blockEscape: false
    property bool wasPresented: false

    readonly property bool messageVisible: messageBox.visible

    visible: false
    modality: Qt.WindowModal

    flags: Qt.Dialog
           | Qt.WindowTitleHint
           | Qt.WindowSystemMenuHint
           | Qt.WindowCloseButtonHint

    color: theme.bg

    // ------------------------------------------------------------
    // Qt Quick Controls Basic 调色板
    // ------------------------------------------------------------

    palette.window: theme.surface
    palette.windowText: theme.textPrimary

    palette.base: theme.surfaceInput
    palette.alternateBase: theme.surfaceSubtle

    palette.text: theme.textPrimary

    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary

    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent

    palette.placeholderText: theme.textTertiary
    palette.mid: theme.border

    palette.light: theme.borderSubtle
    palette.dark: theme.borderStrong

    palette.toolTipBase: theme.surfaceRaised
    palette.toolTipText: theme.textPrimary

    palette.link: theme.accent
    palette.accent: theme.accent

    palette.disabled.windowText: theme.textDisabled
    palette.disabled.text: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.button: theme.disabledBg
    palette.disabled.base: theme.disabledBg

    font: face(theme.fBody)

    // 同时兼容数值型字阶和 QFont 型字阶。
    function face(token, weight) {
        if (typeof token === "number") {
            return Qt.font({
                pixelSize: token,
                weight: weight === undefined ? Font.Normal : weight
            })
        }

        return token
    }

    // ============================================================
    // 共享按钮
    //
    // secondary：常规按钮
    // quiet：工具条、低权重管理操作
    // primary：主要确认操作
    // danger：仅用于最终删除确认
    // ============================================================

    component ActionButton: Basic.Button {
        id: control

        property string variant: "secondary"
        property bool compact: false
        property bool leadingPlus: false

        readonly property bool primary: variant === "primary"
        readonly property bool destructive: variant === "danger"
        readonly property bool quiet: variant === "quiet"

        implicitHeight: compact ? 28 : theme.controlHeight

        implicitWidth: Math.max(
            compact ? 38 : 60,
            implicitContentWidth + leftPadding + rightPadding
        )

        leftPadding: (compact ? 9 : 13) + (leadingPlus ? 18 : 0)
        rightPadding: compact ? 9 : 13

        topPadding: 0
        bottomPadding: 0

        font: typeof theme.fControl === "number"
              ? Qt.font({
                  pixelSize: theme.fControl,
                  weight: control.primary || control.destructive
                          ? Font.DemiBold : Font.Normal
              })
              : theme.fControl

        hoverEnabled: true
        focusPolicy: Qt.StrongFocus

        background: Rectangle {
            id: buttonBackground

            radius: theme.radiusCtl

            color: {
                if (!control.enabled) {
                    return control.quiet
                            ? theme.transparent : theme.disabledBg
                }

                if (control.destructive)
                    return theme.dangerFill

                if (control.primary) {
                    if (control.down)
                        return theme.accentPressed

                    if (control.hovered)
                        return theme.accentHover

                    return theme.accent
                }

                if (control.down)
                    return theme.surfacePressed

                if (control.hovered)
                    return theme.surfaceHover

                return control.quiet
                        ? theme.transparent : theme.surfaceRaised
            }

            border.width: control.visualFocus
                          ? 2
                          : control.primary
                            || control.destructive
                            || control.quiet
                            ? 0 : 1

            border.color: {
                if (control.visualFocus)
                    return theme.focus

                if (!control.enabled)
                    return theme.borderSubtle

                return control.hovered
                        ? theme.borderStrong : theme.border
            }

            opacity: control.destructive && control.enabled
                     ? (control.down
                        ? 0.78
                        : control.hovered ? 0.9 : 1)
                     : 1
        }

        contentItem: Text {
            text: control.text
            font: control.font

            textFormat: Text.PlainText
            elide: Text.ElideRight
            maximumLineCount: 1

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            color: {
                if (!control.enabled)
                    return theme.textDisabled

                if (control.destructive)
                    return theme.onDanger

                if (control.primary)
                    return theme.onAccent

                return theme.textPrimary
            }
        }

        Item {
            id: plusIcon

            visible: control.leadingPlus

            anchors.left: parent.left
            anchors.leftMargin: control.compact ? 8 : 12
            anchors.verticalCenter: parent.verticalCenter

            width: 14
            height: 14

            readonly property color strokeColor:
                !control.enabled
                ? theme.textDisabled
                : control.primary
                  ? theme.onAccent : theme.accent

            Rectangle {
                anchors.centerIn: parent

                width: 12
                height: 1.5
                radius: 0.75

                color: plusIcon.strokeColor
            }

            Rectangle {
                anchors.centerIn: parent

                width: 1.5
                height: 12
                radius: 0.75

                color: plusIcon.strokeColor
            }
        }

        HoverHandler {
            cursorShape: control.enabled
                         ? Qt.PointingHandCursor : Qt.ArrowCursor
        }
    }

    // ============================================================
    // 共享输入框
    // ============================================================

    component Field: Basic.TextField {
        id: field

        implicitHeight: theme.inputHeight

        leftPadding: 10
        rightPadding: 10

        topPadding: 0
        bottomPadding: 0

        selectByMouse: true
        hoverEnabled: true

        verticalAlignment: TextInput.AlignVCenter

        font: typeof theme.fControl === "number"
              ? Qt.font({ pixelSize: theme.fControl })
              : theme.fControl

        color: enabled ? theme.textPrimary : theme.textDisabled

        placeholderTextColor: enabled
                              ? theme.textTertiary : theme.textDisabled

        selectionColor: theme.accent
        selectedTextColor: theme.onAccent

        background: Rectangle {
            radius: theme.radiusCtl

            color: field.enabled
                   ? theme.surfaceInput : theme.disabledBg

            border.width: field.activeFocus ? 2 : 1

            border.color: {
                if (field.activeFocus)
                    return theme.focus

                if (!field.enabled)
                    return theme.borderSubtle

                return field.hovered
                        ? theme.borderStrong : theme.border
            }
        }
    }

    // ============================================================
    // 窗口几何、恢复与激活
    // ============================================================

    function present() {
        const g = app.strategy.geometryFor(geometryKey)

        let restored = false

        // 旧管理器的 550 × 400 几何不应覆盖新 C7 的推荐尺寸。
        // 合法的新尺寸及其他编辑窗口的已有尺寸仍按原机制恢复。
        const legacyManagerGeometry =
            geometryKey === "ChargeDischargeManagerDialog"
            && g
            && g.width !== undefined
            && g.height !== undefined
            && (g.width < minimumWidth || g.height < minimumHeight)

        if (g
                && g.width !== undefined
                && g.height !== undefined
                && !legacyManagerGeometry) {
            width = Math.max(minimumWidth, g.width)
            height = Math.max(minimumHeight, g.height)

            const screens = Qt.application.screens

            for (let i = 0; i < screens.length; ++i) {
                const s = screens[i]

                if (g.x + width > s.virtualX + 40
                        && g.x < s.virtualX + s.width - 40
                        && g.y >= s.virtualY
                        && g.y < s.virtualY + s.height - 40) {
                    x = g.x
                    y = g.y

                    restored = true
                    break
                }
            }
        }

        if (!restored && transientParent) {
            x = Math.round(
                transientParent.x
                + (transientParent.width - width) / 2
            )

            y = Math.round(
                transientParent.y
                + (transientParent.height - height) / 2
            )

            // 新窗口居中后，避免标题栏被放到父窗口所在屏幕之外。
            const targetScreen = transientParent.screen

            if (targetScreen) {
                const left = targetScreen.virtualX
                const top = targetScreen.virtualY

                const right = left + targetScreen.width
                const bottom = top + targetScreen.height

                x = Math.max(
                    left,
                    Math.min(x, Math.max(left, right - width))
                )

                y = Math.max(
                    top,
                    Math.min(y, Math.max(top, bottom - height))
                )
            }
        }

        wasPresented = true

        show()
        raise()
        requestActivate()
    }

    onVisibleChanged: {
        if (!visible && wasPresented) {
            app.strategy.saveGeometry(
                geometryKey, x, y, width, height
            )
        }
    }

    // ============================================================
    // 既有通用消息接口
    // ============================================================

    function alert(titleText, message) {
        messageBox.kind = "alert"
        messageBox.title = titleText
        messageBox.message = message

        messageBox.yesCallback = null
        messageBox.noCallback = null

        messageBox.open()
    }

    function report(result) {
        if (result.ok)
            return true

        alert(result.title || qsTr("错误"), result.error || qsTr("操作失败"))

        return false
    }

    // destructive 为可选参数。
    // 原三参数调用保持“是 / 否”的确认行为。
    function ask(message, yesCallback, noCallback, destructive) {
        messageBox.kind = destructive ? "delete" : "confirm"
        messageBox.title = destructive ? qsTr("删除省份") : qsTr("确认")

        messageBox.message = message
        messageBox.yesCallback = yesCallback
        messageBox.noCallback = noCallback || null

        messageBox.open()
    }

    function prompt(titleText, message, initial, callback) {
        messageBox.kind = "prompt"
        messageBox.title = titleText
        messageBox.message = message

        messageBox.yesCallback = callback
        messageBox.noCallback = null

        promptInput.text = initial

        messageBox.open()
    }

    Shortcut {
        sequence: "Escape"
        context: Qt.WindowShortcut

        enabled: shell.visible
                 && shell.active
                 && !shell.messageVisible
                 && !shell.blockEscape

        onActivated: shell.close()
    }

    // ============================================================
    // 通用模态对话框
    // ============================================================

    Basic.Dialog {
        id: messageBox

        property string kind: "alert"
        property string message: ""

        property var yesCallback: null
        property var noCallback: null

        readonly property bool isAlert: kind === "alert"
        readonly property bool isPrompt: kind === "prompt"
        readonly property bool isDelete: kind === "delete"
        readonly property bool isConfirm: kind === "confirm"

        parent: shell.contentItem

        modal: true
        focus: true

        width: Math.min(
            isDelete ? 452 : 420,
            shell.width - 32
        )

        padding: 20

        x: Math.round((shell.width - width) / 2)
        y: Math.round((shell.height - height) / 2)

        closePolicy: Popup.CloseOnEscape

        header: null
        footer: null

        background: Rectangle {
            color: theme.surfaceRaised
            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.border
        }

        contentItem: ColumnLayout {
            spacing: 14

            Basic.Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: messageBox.title
                textFormat: Text.PlainText

                color: theme.textPrimary

                font: shell.face(
                    theme.fDialogTitle, Font.DemiBold
                )

                wrapMode: Text.Wrap
            }

            Flickable {
                id: messageViewport

                Layout.fillWidth: true
                Layout.minimumWidth: 0

                Layout.preferredHeight: Math.min(
                    messageText.implicitHeight,
                    Math.max(
                        48,
                        shell.height
                        - (messageBox.isPrompt ? 218 : 168)
                    )
                )

                clip: true

                contentWidth: width
                contentHeight: messageText.implicitHeight

                boundsBehavior: Flickable.StopAtBounds
                flickableDirection: Flickable.VerticalFlick

                interactive: contentHeight > height

                ScrollBar.vertical: Basic.ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                Basic.Label {
                    id: messageText

                    width: Math.max(
                        0,
                        messageViewport.width - 10
                    )

                    text: messageBox.message
                    textFormat: Text.PlainText

                    wrapMode: Text.Wrap

                    color: theme.textPrimary
                    font: shell.face(theme.fBody)
                }
            }

            Field {
                id: promptInput

                Layout.fillWidth: true
                Layout.preferredHeight: theme.inputHeight

                visible: messageBox.isPrompt

                Accessible.name: messageBox.message

                onAccepted: messageBox.accept()
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                ActionButton {
                    id: rejectButton

                    Layout.preferredWidth: 84
                    Layout.preferredHeight: theme.primaryHeight

                    visible: !messageBox.isAlert

                    text: messageBox.isConfirm ? qsTr("否") : qsTr("取消")

                    onClicked: messageBox.reject()
                }

                ActionButton {
                    id: acceptButton

                    Layout.preferredWidth: 84
                    Layout.preferredHeight: theme.primaryHeight

                    text: messageBox.isDelete
                          ? qsTr("删除")
                          : messageBox.isConfirm ? qsTr("是") : qsTr("确定")

                    variant: messageBox.isDelete
                             ? "danger" : "primary"

                    onClicked: messageBox.accept()
                }
            }
        }

        onOpened: {
            messageViewport.contentY = 0

            if (isPrompt) {
                promptInput.forceActiveFocus()
                promptInput.selectAll()

            } else if (isDelete || isConfirm) {
                // 破坏性操作不将初始焦点放在确认按钮上。
                rejectButton.forceActiveFocus()

            } else {
                acceptButton.forceActiveFocus()
            }
        }

        onAccepted: {
            const fn = yesCallback
            const value = promptInput.text
            const passValue = isPrompt

            yesCallback = null
            noCallback = null

            if (fn) {
                Qt.callLater(function() {
                    if (passValue)
                        fn(value)
                    else
                        fn()
                })
            }
        }

        onRejected: {
            const fn = noCallback

            yesCallback = null
            noCallback = null

            if (fn)
                Qt.callLater(fn)
        }
    }
}
