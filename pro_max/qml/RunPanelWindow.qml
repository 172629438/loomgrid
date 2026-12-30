import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../../qml_kit"

ApplicationWindow {
    id: root

    required property var api
    required property var skin

    property int defaultWidth: 1000
    property int defaultHeight: 700
    property bool panelActive: false

    readonly property color bg: skin.bg0
    readonly property color card: skin.bg1
    readonly property color raised: skin.bg2
    readonly property color ink: skin.text0
    readonly property color muted: skin.text1
    readonly property color accent: skin.accent
    readonly property color line: skin.line0
    readonly property color danger: skin.danger

    readonly property int bodySize: skin.fsBody
    readonly property int smallSize: skin.fsSmall
    readonly property int radius: skin.radMd

    readonly property color accentWash:
        Qt.rgba(accent.r, accent.g, accent.b, 0.13)

    readonly property color dangerWash:
        Qt.rgba(danger.r, danger.g, danger.b, 0.12)

    // 若现有 theme 已提供 warning / accentWarm，改为对应 token。
    readonly property color warning:
        skin.accentWarm !== undefined ? skin.accentWarm : skin.danger

    readonly property color warningWash:
        Qt.rgba(warning.r, warning.g, warning.b, 0.16)

    signal starting()
    signal stopping()
    signal noticeAcknowledged()

    // 窗口进退场：内容淡入 + 0.985→1 / 淡出 150ms 后再 hide。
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
    modality: Qt.ApplicationModal
    color: bg

    font.pixelSize: bodySize

    palette.window: bg
    palette.windowText: ink
    palette.base: card
    palette.alternateBase: raised
    palette.text: ink
    palette.button: raised
    palette.buttonText: ink
    palette.highlight: accent
    palette.highlightedText: bg
    palette.placeholderText: muted
    palette.mid: line

    function present() {
        let g = api.geometry()

        width = Math.max(minimumWidth, g.width || defaultWidth)
        height = Math.max(minimumHeight, g.height || defaultHeight)

        if (g.x !== undefined && g.y !== undefined) {
            x = g.x
            y = g.y
        } else if (transientParent) {
            x = transientParent.x + (transientParent.width - width) / 2
            y = transientParent.y + (transientParent.height - height) / 2
        }

        panelActive = true
        starting()
        show()
        raise()
        requestActivate()
        windowFade.enter()
    }

    function dismiss() {
        if (!panelActive)
            return

        api.saveGeometry(x, y, width, height)
        panelActive = false

        messageBox.close()
        stopping()

        // 退场：淡出后再 hide；reduced-motion 时直接 hide。
        if (theme.motionOn && visible)
            windowFade.leave()
        else
            hide()
    }

    function inform(caption, message) {
        messageBox.title = caption
        messageLabel.text = message
        messageBox.open()
    }

    onClosing: function(close) {
        // 只有可见窗口的关闭才算「用户取消」；隐形的（已被 Quit 广播 close()）必须放行。
        if (panelActive && visible) {
            close.accepted = false
            api.cancel()
        }
    }

    Connections {
        target: root.api

        function onShowRequested() {
            root.present()
        }

        function onHideRequested() {
            root.dismiss()
        }

        function onNotice(title, message) {
            root.inform(title, message)
        }
    }

    Dialog {
        enter: LgPopupIn {}
        exit: LgPopupOut {}
        id: messageBox

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true
        width: Math.min(560, root.width - 72)

        closePolicy: Popup.NoAutoClose
        standardButtons: Dialog.Ok

        contentItem: Label {
            id: messageLabel
            color: root.ink
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
            padding: 8
        }

        onAccepted: root.noticeAcknowledged()
    }
}
