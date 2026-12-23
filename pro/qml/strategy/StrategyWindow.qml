import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: shell

    property string geometryKey: ""
    property bool blockEscape: false
    property bool wasPresented: false

    readonly property bool messageVisible: messageBox.visible

    visible: false
    modality: Qt.WindowModal
    flags: Qt.Dialog | Qt.WindowTitleHint
           | Qt.WindowSystemMenuHint | Qt.WindowCloseButtonHint

    color: theme.bgBase

    palette.window: theme.bgPanel
    palette.windowText: theme.textPrimary
    palette.base: theme.bgRaised
    palette.text: theme.textPrimary
    palette.button: theme.bgRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.accentInk
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.lineSubtle

    function present() {
        const g = app.strategy.geometryFor(geometryKey)

        let restored = false

        if (g.width !== undefined && g.height !== undefined) {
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
                transientParent.x + (transientParent.width - width) / 2
            )

            y = Math.round(
                transientParent.y + (transientParent.height - height) / 2
            )
        }

        wasPresented = true
        show()
        raise()
        requestActivate()
    }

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

        alert(result.title || "错误", result.error || "操作失败")
        return false
    }

    function ask(message, yesCallback, noCallback) {
        messageBox.kind = "confirm"
        messageBox.title = "确认"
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

    onVisibleChanged: {
        if (!visible && wasPresented) {
            app.strategy.saveGeometry(
                geometryKey, x, y, width, height
            )
        }
    }

    Shortcut {
        sequence: "Escape"
        context: Qt.WindowShortcut
        enabled: shell.visible
                 && shell.active
                 && !messageBox.visible
                 && !shell.blockEscape

        onActivated: shell.close()
    }

    Dialog {
        id: messageBox

        property string kind: "alert"
        property string message: ""
        property var yesCallback: null
        property var noCallback: null

        parent: shell.contentItem

        modal: true
        focus: true

        width: Math.min(420, shell.width - 32)

        x: Math.round((shell.width - width) / 2)
        y: Math.round((shell.height - height) / 2)

        closePolicy: Popup.CloseOnEscape

        contentItem: ColumnLayout {
            spacing: 12

            Label {
                Layout.fillWidth: true

                text: messageBox.message
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: theme.textPrimary
                font.pixelSize: theme.fs3
            }

            TextField {
                id: promptInput

                Layout.fillWidth: true
                visible: messageBox.kind === "prompt"
                selectByMouse: true

                onAccepted: messageBox.accept()
            }
        }

        footer: RowLayout {
            spacing: 8

            Item {
                Layout.fillWidth: true
            }

            Button {
                text: messageBox.kind === "confirm" ? "是" : "确定"
                onClicked: messageBox.accept()
            }

            Button {
                visible: messageBox.kind !== "alert"
                text: messageBox.kind === "confirm" ? "否" : "取消"
                onClicked: messageBox.reject()
            }
        }

        onOpened: {
            if (kind === "prompt") {
                promptInput.forceActiveFocus()
                promptInput.selectAll()
            }
        }

        onAccepted: {
            const fn = yesCallback
            const value = promptInput.text
            const isPrompt = kind === "prompt"

            yesCallback = null
            noCallback = null

            if (fn) {
                Qt.callLater(function() {
                    if (isPrompt)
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
