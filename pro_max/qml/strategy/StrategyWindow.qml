
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: host

    required property var api
    required property var skin

    required property string geometryKey

    property int initialWidth: 550
    property int initialHeight: 420

    property bool geometryReady: false

    readonly property color bgColor:
        skin.bg

    readonly property color panelColor:
        skin.bg2 ?? skin.bg

    readonly property color raisedColor:
        skin.bg3 ?? panelColor

    readonly property color textColor:
        skin.text

    readonly property color mutedColor:
        skin.text2 ?? skin.text

    readonly property color accentColor:
        skin.accent

    readonly property color dangerColor:
        skin.danger

    readonly property color lineColor:
        skin.line

    readonly property color successColor:
        skin.success ?? skin.accent

    readonly property color warningColor:
        skin.warning ?? skin.accent

    readonly property int fontSmall:
        skin.fsSm ?? 12

    readonly property int fontNormal:
        skin.fsMd ?? 14

    readonly property int fontLarge:
        skin.fsLg ?? 17

    readonly property int radiusSmall:
        skin.radSm ?? 5

    readonly property int radiusNormal:
        skin.radMd ?? 8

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
    palette.base: panelColor
    palette.alternateBase: raisedColor
    palette.text: textColor
    palette.button: panelColor
    palette.buttonText: textColor
    palette.highlight: accentColor
    palette.highlightedText: skin.textOnAccent ?? bgColor
    palette.placeholderText: mutedColor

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
        }
    }

    function onExistingScreen(px, py, w, h) {
        let screens = Qt.application.screens

        for (let i = 0; i < screens.length; ++i) {
            let s = screens[i]

            let left = Math.max(px, s.virtualX)
            let top = Math.max(py, s.virtualY)

            let right = Math.min(
                px + w,
                s.virtualX + s.width
            )

            let bottom = Math.min(
                py + h,
                s.virtualY + s.height
            )

            if (right - left >= 100 && bottom - top >= 60) {
                return true
            }
        }

        return false
    }

    function present() {
        let g = api.loadGeometry(geometryKey)

        if (g && g.width && g.height) {
            width = Math.max(minimumWidth, g.width)
            height = Math.max(minimumHeight, g.height)

            if (onExistingScreen(g.x, g.y, width, height)) {
                x = g.x
                y = g.y
            } else {
                centerOnParent()
            }
        } else {
            width = initialWidth
            height = initialHeight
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

        if (!result.ok) {
            warn(
                result.title || "操作失败",
                result.message || "未知错误"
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

        padding: 18

        closePolicy: Popup.CloseOnEscape

        enter: Transition {}
        exit: Transition {}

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

        background: Rectangle {
            color: host.panelColor
            radius: host.radiusNormal

            border.width: 1
            border.color: host.lineColor
        }

        header: Label {
            text: messageDialog.title

            color: host.textColor

            font.pixelSize: host.fontLarge
            font.bold: true

            leftPadding: 18
            rightPadding: 18
            topPadding: 16
            bottomPadding: 4
        }

        contentItem: ColumnLayout {
            spacing: 14

            ScrollView {
                Layout.fillWidth: true

                Layout.preferredHeight: Math.min(
                    Math.max(42, messageText.implicitHeight + 8),
                    Math.max(80, host.height - 210)
                )

                clip: true

                TextArea {
                    id: messageText

                    text: messageDialog.message
                    textFormat: TextEdit.PlainText

                    color: host.textColor

                    readOnly: true
                    selectByMouse: true
                    wrapMode: TextEdit.Wrap

                    background: null
                }
            }

            TextField {
                id: inputField

                Layout.fillWidth: true
                Layout.preferredHeight: 38

                visible: messageDialog.mode === "input"

                selectByMouse: true

                onAccepted: messageDialog.submit()
            }

            ComboBox {
                id: choiceField

                Layout.fillWidth: true
                Layout.preferredHeight: 38

                visible: messageDialog.mode === "choice"
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: 10

                Item {
                    Layout.fillWidth: true
                }

                StrategyButton {
                    skin: host.skin

                    text: "取消"

                    visible: messageDialog.mode !== "info"

                    onClicked: messageDialog.close()
                }

                StrategyButton {
                    id: messageOk

                    skin: host.skin

                    text: "确定"

                    kind: messageDialog.mode === "confirm"
                          ? "danger"
                          : "primary"

                    onClicked: messageDialog.submit()
                }
            }
        }
    }
}
