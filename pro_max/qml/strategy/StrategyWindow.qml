import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../../../qml_kit"

ApplicationWindow {
    id: host

    required property var api
    required property var skin

    required property string geometryKey

    property int initialWidth: 550
    property int initialHeight: 420

    property bool geometryReady: false

    // 子窗口默认沿用原有几何恢复行为。
    // 仅由明确扩大最小尺寸的管理器启用旧尺寸迁移。
    property bool resetUndersizedGeometry: false

    // 子类有独立菜单时，可阻止 Escape 穿透到整个窗口。
    property bool blockWindowEscape: false

    // Fluent Workspace 颜色。
    // 优先使用正式 token，同时兼容策略家族已有 skin 别名。
    readonly property color bgColor:
        skin.bg
        ?? skin.bg0
        ?? skin.bg1

    readonly property color panelColor:
        skin.surface
        ?? skin.bg2
        ?? skin.bg1
        ?? bgColor

    readonly property color raisedColor:
        skin.surfaceRaised
        ?? skin.bg3
        ?? skin.bg2
        ?? panelColor

    readonly property color subtleColor:
        skin.surfaceSubtle
        ?? skin.bg1
        ?? bgColor

    readonly property color inputColor:
        skin.surfaceInput
        ?? panelColor

    readonly property color hoverColor:
        skin.surfaceHover
        ?? tint(accentColor, 0.08)

    readonly property color pressedColor:
        skin.surfacePressed
        ?? tint(accentColor, 0.14)

    readonly property color textColor:
        skin.textPrimary
        ?? skin.text0
        ?? skin.text

    readonly property color mutedColor:
        skin.textSecondary
        ?? skin.text1
        ?? skin.text2
        ?? textColor

    readonly property color tertiaryColor:
        skin.textTertiary
        ?? skin.text2
        ?? mutedColor

    readonly property color disabledTextColor:
        skin.textDisabled
        ?? tertiaryColor

    readonly property color accentColor:
        skin.accent

    readonly property color onAccentColor:
        skin.onAccent
        ?? skin.textOnAccent
        ?? bgColor

    readonly property color dangerColor:
        skin.danger

    readonly property color lineColor:
        skin.border
        ?? skin.line0
        ?? skin.line
        ?? tint(textColor, 0.18)

    readonly property color subtleLineColor:
        skin.borderSubtle
        ?? tint(lineColor, 0.65)

    readonly property color strongLineColor:
        skin.borderStrong
        ?? lineColor

    readonly property color focusColor:
        skin.focus
        ?? accentColor

    readonly property color selectionColor:
        skin.selection
        ?? tint(accentColor, 0.14)

    readonly property color selectionHoverColor:
        skin.selectionHover
        ?? tint(accentColor, 0.20)

    readonly property color disabledBackgroundColor:
        skin.disabledBg
        ?? subtleColor

    readonly property color successColor:
        skin.ok
        ?? skin.success
        ?? accentColor

    readonly property color successBackgroundColor:
        skin.okBg
        ?? Qt.tint(
            panelColor,
            tint(successColor, 0.09)
        )

    readonly property color warningColor:
        skin.warn
        ?? skin.warning
        ?? skin.accentWarm
        ?? accentColor

    readonly property color warningBackgroundColor:
        skin.warnBg
        ?? Qt.tint(
            panelColor,
            tint(warningColor, 0.09)
        )

    readonly property color infoColor:
        skin.info
        ?? accentColor

    readonly property color infoBackgroundColor:
        skin.infoBg
        ?? Qt.tint(
            panelColor,
            tint(infoColor, 0.07)
        )

    // 字阶兼容整数像素值及带 pixelSize 的字体对象。
    // 保留 fontSmall / fontNormal / fontLarge 等旧属性名。
    readonly property int fontSmall:
        tokenPixelSize(
            skin.fCaption,
            skin.fsSmall ?? skin.fsSm ?? 12
        )

    readonly property int fontNormal:
        tokenPixelSize(
            skin.fBody,
            skin.fsBody ?? skin.fsMd ?? 14
        )

    readonly property int fontLarge:
        tokenPixelSize(
            skin.fDialogTitle,
            skin.fsLg ?? 17
        )

    readonly property int fontControl:
        tokenPixelSize(
            skin.fControl,
            fontNormal
        )

    readonly property int fontTable:
        tokenPixelSize(
            skin.fTable,
            fontNormal
        )

    readonly property int fontTableHeader:
        tokenPixelSize(
            skin.fTableHeader,
            fontSmall
        )

    readonly property int fontSection:
        tokenPixelSize(
            skin.fSectionTitle,
            16
        )

    readonly property int fontPageTitle:
        tokenPixelSize(
            skin.fPageTitle,
            20
        )

    readonly property int radiusSmall:
        skin.radiusCtl
        ?? skin.radSm
        ?? 5

    readonly property int radiusNormal:
        skin.radiusPanel
        ?? skin.radMd
        ?? 8

    readonly property int radiusMenuValue:
        skin.radiusMenu
        ?? radiusNormal

    readonly property bool messageVisible:
        messageDialog.visible

    visible: false

    modality: Qt.WindowModal

    flags: Qt.Dialog
           | Qt.WindowTitleHint
           | Qt.WindowSystemMenuHint
           | Qt.WindowCloseButtonHint
           | Qt.WindowMinMaxButtonsHint

    width: initialWidth
    height: initialHeight

    color: bgColor

    font.pixelSize: fontNormal

    palette.window: bgColor
    palette.windowText: textColor

    palette.base: inputColor
    palette.alternateBase: subtleColor

    palette.text: textColor

    palette.button: panelColor
    palette.buttonText: textColor

    palette.highlight: accentColor
    palette.highlightedText: onAccentColor

    palette.placeholderText: mutedColor

    palette.toolTipBase: raisedColor
    palette.toolTipText: textColor

    palette.light: subtleColor
    palette.midlight: subtleLineColor
    palette.mid: lineColor
    palette.dark: strongLineColor

    palette.disabled.windowText: disabledTextColor
    palette.disabled.text: disabledTextColor
    palette.disabled.buttonText: disabledTextColor
    palette.disabled.button: disabledBackgroundColor
    palette.disabled.base: disabledBackgroundColor

    function tokenPixelSize(token, fallback) {
        if (typeof token === "number"
                && isFinite(token)
                && token > 0) {
            return Math.round(token)
        }

        if (token !== undefined
                && token !== null
                && typeof token === "object"
                && typeof token.pixelSize === "number"
                && token.pixelSize > 0) {
            return Math.round(token.pixelSize)
        }

        return fallback
    }

    function tint(c, alpha) {
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    function centerOnParent() {
        if (transientParent) {
            x = Math.round(
                transientParent.x
                + (transientParent.width - width) / 2
            )

            y = Math.round(
                transientParent.y
                + (transientParent.height - height) / 2
            )

            return
        }

        let screens = Qt.application.screens

        if (!screens || screens.length === 0) {
            return
        }

        let targetScreen = screen || screens[0]

        x = Math.round(
            targetScreen.virtualX
            + (targetScreen.width - width) / 2
        )

        y = Math.round(
            targetScreen.virtualY
            + (targetScreen.height - height) / 2
        )
    }

    function onExistingScreen(px, py, w, h) {
        if (typeof px !== "number"
                || typeof py !== "number"
                || !isFinite(px)
                || !isFinite(py)) {
            return false
        }

        let screens = Qt.application.screens

        for (let i = 0; i < screens.length; ++i) {
            let s = screens[i]

            let left = Math.max(
                px,
                s.virtualX
            )

            let top = Math.max(
                py,
                s.virtualY
            )

            let right = Math.min(
                px + w,
                s.virtualX + s.width
            )

            let bottom = Math.min(
                py + h,
                s.virtualY + s.height
            )

            if (right - left >= 100
                    && bottom - top >= 60) {
                return true
            }
        }

        return false
    }

    function present() {
        let g = api.loadGeometry(geometryKey)

        let validGeometry =
            g
            && typeof g.width === "number"
            && typeof g.height === "number"
            && isFinite(g.width)
            && isFinite(g.height)
            && g.width > 0
            && g.height > 0

        let undersized =
            validGeometry
            && (g.width < minimumWidth
                || g.height < minimumHeight)

        if (validGeometry
                && !(resetUndersizedGeometry && undersized)) {
            width = Math.max(
                minimumWidth,
                g.width
            )

            height = Math.max(
                minimumHeight,
                g.height
            )

            if (onExistingScreen(
                    g.x,
                    g.y,
                    width,
                    height
                )) {
                x = g.x
                y = g.y
            } else {
                centerOnParent()
            }
        } else {
            width = Math.max(
                minimumWidth,
                initialWidth
            )

            height = Math.max(
                minimumHeight,
                initialHeight
            )

            centerOnParent()
        }

        geometryReady = true

        show()
        raise()
        requestActivate()
    }

    function persistGeometry() {
        if (!geometryReady) {
            return
        }

        api.saveGeometry(
            geometryKey,
            x,
            y,
            width,
            height
        )
    }

    function run(operation, args) {
        let result = api.call(
            operation,
            args === undefined ? ({}) : args
        )

        if (!result || !result.ok) {
            warn(
                result && result.title
                ? result.title
                : qsTr("操作失败"),
                result && result.message
                ? result.message
                : qsTr("未知错误")
            )

            return null
        }

        return result
    }

    function showMessage(
        title,
        message,
        mode,
        value,
        choices,
        callback
    ) {
        messageDialog.mode = mode
        messageDialog.title = title
        messageDialog.message = message
        messageDialog.callback = callback

        inputField.text = value || ""

        choiceField.model = choices || []
        choiceField.currentIndex = 0

        messageDialog.open()

        if (mode === "input") {
            inputField.forceActiveFocus()
            inputField.selectAll()
        } else if (mode === "choice") {
            choiceField.forceActiveFocus()
        } else {
            messageOk.forceActiveFocus()
        }
    }

    function warn(title, message) {
        showMessage(
            title,
            message,
            "info",
            "",
            [],
            null
        )
    }

    function confirm(title, message, callback) {
        showMessage(
            title,
            message,
            "confirm",
            "",
            [],
            callback
        )
    }

    function prompt(title, message, value, callback) {
        showMessage(
            title,
            message,
            "input",
            value,
            [],
            callback
        )
    }

    function choose(title, message, choices, callback) {
        showMessage(
            title,
            message,
            "choice",
            "",
            choices,
            callback
        )
    }

    onVisibleChanged: {
        if (!visible && geometryReady) {
            persistGeometry()

            if (messageDialog.visible) {
                messageDialog.close()
            }
        }
    }

    Shortcut {
        sequence: "Escape"

        enabled: host.visible
                 && host.active
                 && !host.blockWindowEscape
                 && !messageDialog.visible

        onActivated: host.close()
    }

    Dialog {
        id: messageDialog

        property string mode: "info"
        property string message: ""

        property var callback: null

        parent: host.contentItem

        modal: true
        focus: true

        anchors.centerIn: parent

        width: Math.min(
            530,
            Math.max(280, host.width - 48)
        )

        padding: 0

        spacing: 0

        closePolicy: Popup.CloseOnEscape

        enter: LgPopupIn {}
        exit: LgPopupOut {}

        palette.window: host.panelColor
        palette.windowText: host.textColor

        palette.base: host.inputColor
        palette.text: host.textColor

        palette.button: host.panelColor
        palette.buttonText: host.textColor

        palette.highlight: host.accentColor
        palette.highlightedText: host.onAccentColor

        palette.placeholderText: host.mutedColor

        function submit() {
            let cb = callback
            let value

            if (mode === "input") {
                value = inputField.text
            } else if (mode === "choice") {
                value = choiceField.currentIndex
            } else {
                value = true
            }

            callback = null

            close()

            if (cb) {
                cb(value)
            }
        }

        onAboutToHide: {
            callback = null

            if (choiceField.popup.visible) {
                choiceField.popup.close()
            }
        }

        background: Rectangle {
            color: host.panelColor

            radius: host.radiusNormal

            border.width: 1
            border.color: host.lineColor
        }

        header: Item {
            implicitHeight: 54

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 22
                anchors.rightMargin: 22

                anchors.topMargin: 14
                anchors.bottomMargin: 6

                spacing: 10

                Rectangle {
                    visible: messageDialog.mode === "confirm"

                    Layout.preferredWidth: 4
                    Layout.preferredHeight: 20

                    radius: 2

                    color: host.dangerColor
                }

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: messageDialog.title

                    textFormat: Text.PlainText

                    color: host.textColor

                    font.pixelSize: host.fontLarge
                    font.weight: Font.DemiBold

                    verticalAlignment: Text.AlignVCenter

                    elide: Text.ElideRight
                }
            }
        }

        contentItem: ColumnLayout {
            spacing: 0

            Item {
                Layout.fillWidth: true

                Layout.preferredHeight:
                    messageBody.implicitHeight + 22

                ColumnLayout {
                    id: messageBody

                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top

                    anchors.leftMargin: 22
                    anchors.rightMargin: 22
                    anchors.topMargin: 4

                    spacing: 14

                    ScrollView {
                        id: messageScroll

                        Layout.fillWidth: true

                        Layout.preferredHeight: Math.min(
                            Math.max(
                                32,
                                messageText.implicitHeight + 4
                            ),
                            Math.max(
                                80,
                                host.height - 246
                            )
                        )

                        clip: true

                        contentWidth: availableWidth

                        ScrollBar.horizontal.policy:
                            ScrollBar.AlwaysOff

                        ScrollBar.vertical.policy:
                            ScrollBar.AsNeeded

                        TextArea {
                            Accessible.name: qsTr("消息内容")
                            id: messageText

                            width: messageScroll.availableWidth

                            text: messageDialog.message

                            textFormat: TextEdit.PlainText

                            color: host.textColor

                            selectionColor: host.accentColor
                            selectedTextColor: host.onAccentColor

                            font.pixelSize: host.fontNormal

                            readOnly: true
                            selectByMouse: true

                            activeFocusOnTab: false

                            wrapMode: TextEdit.Wrap

                            leftPadding: 0
                            rightPadding: 12
                            topPadding: 2
                            bottomPadding: 2

                            background: null

                            onTextChanged: cursorPosition = 0
                        }
                    }

                    LgTextField {
                        Accessible.name: qsTr("输入内容")
                        id: inputField

                        Layout.fillWidth: true

                        Layout.preferredHeight:
                            host.skin.primaryHeight ?? 36

                        visible: messageDialog.mode === "input"

                        selectByMouse: true

                        leftPadding: 10
                        rightPadding: 10

                        color: host.textColor

                        placeholderTextColor: host.tertiaryColor

                        selectionColor: host.accentColor
                        selectedTextColor: host.onAccentColor

                        font.pixelSize: host.fontControl

                        background: Rectangle {
                            radius: host.radiusSmall

                            color: inputField.enabled
                                   ? host.inputColor
                                   : host.disabledBackgroundColor

                            border.width: inputField.activeFocus
                                          ? 2
                                          : 1

                            border.color: inputField.activeFocus
                                          ? host.focusColor
                                          : host.lineColor
                        }

                        onAccepted: messageDialog.submit()
                    }

                    LgCombo {
                        Accessible.name: qsTr("选择项")
                        id: choiceField

                        Layout.fillWidth: true

                        Layout.preferredHeight:
                            host.skin.primaryHeight ?? 36

                        visible: messageDialog.mode === "choice"

                        hoverEnabled: true

                        leftPadding: 10
                        rightPadding: 34

                        font.pixelSize: host.fontControl

                        palette.window: host.panelColor
                        palette.windowText: host.textColor
                        palette.base: host.inputColor
                        palette.text: host.textColor
                        palette.button: host.inputColor
                        palette.buttonText: host.textColor

                        palette.highlight: host.accentColor

                        palette.highlightedText:
                            host.onAccentColor

                        contentItem: Label {
                            text: choiceField.displayText

                            textFormat: Text.PlainText

                            color: choiceField.enabled
                                   ? host.textColor
                                   : host.disabledTextColor

                            font.pixelSize: host.fontControl

                            verticalAlignment: Text.AlignVCenter

                            elide: Text.ElideRight
                        }

                        indicator: Item {
                            x: choiceField.width - width - 11

                            y: Math.round(
                                (choiceField.height - height) / 2
                            )

                            width: 14
                            height: 14

                            Rectangle {
                                anchors.centerIn: parent

                                anchors.horizontalCenterOffset: -2

                                width: 6.5
                                height: 1.5

                                radius: 0.75

                                rotation: 45

                                color: host.mutedColor

                                antialiasing: true
                            }

                            Rectangle {
                                anchors.centerIn: parent

                                anchors.horizontalCenterOffset: 2

                                width: 6.5
                                height: 1.5

                                radius: 0.75

                                rotation: -45

                                color: host.mutedColor

                                antialiasing: true
                            }
                        }

                        background: Rectangle {
                            radius: host.radiusSmall

                            color: {
                                if (!choiceField.enabled) {
                                    return host.disabledBackgroundColor
                                }

                                if (choiceField.down) {
                                    return host.pressedColor
                                }

                                if (choiceField.hovered) {
                                    return host.hoverColor
                                }

                                return host.inputColor
                            }

                            border.width:
                                choiceField.activeFocus ? 2 : 1

                            border.color:
                                choiceField.activeFocus
                                ? host.focusColor
                                : host.lineColor
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1

                color: host.subtleLineColor
            }

            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 62

                RowLayout {
                    anchors.fill: parent

                    anchors.leftMargin: 22
                    anchors.rightMargin: 22

                    spacing: 10

                    Item {
                        Layout.fillWidth: true
                    }

                    StrategyButton {
                        skin: host.skin

                        Layout.preferredWidth: 88

                        Layout.preferredHeight:
                            host.skin.primaryHeight ?? 36

                        text: qsTr("取消")

                        visible: messageDialog.mode !== "info"

                        onClicked: messageDialog.close()
                    }

                    StrategyButton {
                        id: messageOk

                        skin: host.skin

                        Layout.preferredWidth: 92

                        Layout.preferredHeight:
                            host.skin.primaryHeight ?? 36

                        text: qsTr("确定")

                        kind: messageDialog.mode === "confirm"
                              ? "danger"
                              : "primary"

                        onClicked: messageDialog.submit()
                    }
                }
            }
        }
    }
}
