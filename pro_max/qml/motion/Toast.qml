import QtQuick
import QtQuick.Controls.Basic as B

Rectangle {
    id: root

    required property Motion motion

    required property string message
    required property string kind
    required property int lifetime

    readonly property var tk: motion.tokens

    readonly property color accentColor: {
        switch (kind) {
        case "success":
            return "#5A9E6F"
        case "warning":
            return "#D4915E"
        case "error":
            return tk.danger
        default:
            return tk.accent
        }
    }

    readonly property string symbol: {
        switch (kind) {
        case "success":
            return "✓"
        case "warning":
            return "⚠"
        case "error":
            return "✕"
        default:
            return "i"
        }
    }

    property bool dismissing: false
    property bool completed: false
    property real offsetY: 0

    signal closed()

    implicitWidth: 460
    implicitHeight: Math.max(52, body.implicitHeight + 24)

    height: implicitHeight

    radius: tk.rad3

    color: Qt.tint(
        tk.bgPanel,
        Qt.rgba(
            accentColor.r,
            accentColor.g,
            accentColor.b,
            0.13
        )
    )

    border.width: 1
    border.color: accentColor

    transform: Translate {
        y: root.offsetY
    }

    function dismiss() {
        if (dismissing || completed)
            return

        dismissing = true

        timeout.stop()
        entrance.stop()

        if (!motion.animated) {
            complete()
            return
        }

        leave.start()
    }

    function complete() {
        if (completed)
            return

        completed = true

        timeout.stop()

        closed()
    }

    Component.onCompleted: {
        if (motion.animated) {
            opacity = 0
            offsetY = -40
            entrance.start()
        }

        timeout.start()
    }

    Timer {
        id: timeout

        repeat: false
        interval: Math.max(1, root.lifetime)

        onTriggered: root.dismiss()
    }

    ParallelAnimation {
        id: entrance

        NumberAnimation {
            target: root
            property: "opacity"

            to: 1

            duration: root.motion.d3
            easing.type: Easing.OutCubic
        }

        NumberAnimation {
            target: root
            property: "offsetY"

            to: 0

            duration: root.motion.d4
            easing.type: Easing.OutBack
        }
    }

    NumberAnimation {
        id: leave

        target: root
        property: "opacity"

        to: 0

        duration: root.motion.d2
        easing.type: Easing.InOutCubic

        onFinished: root.complete()
    }

    Connections {
        target: root.motion

        function onReduceMotionChanged() {
            if (!root.motion.reduceMotion)
                return

            entrance.stop()
            leave.stop()

            if (root.dismissing) {
                root.complete()
            } else {
                root.opacity = 1
                root.offsetY = 0
            }
        }
    }

    Text {
        id: icon

        anchors.left: parent.left
        anchors.leftMargin: 16

        anchors.verticalCenter: parent.verticalCenter

        width: 24

        text: root.symbol

        font.pixelSize: root.tk.fs5
        font.bold: true

        color: root.accentColor

        horizontalAlignment: Text.AlignHCenter
    }

    Text {
        id: body

        anchors.left: icon.right
        anchors.leftMargin: 10

        anchors.right: closeButton.left
        anchors.rightMargin: 10

        anchors.verticalCenter: parent.verticalCenter

        text: root.message
        textFormat: Text.PlainText

        wrapMode: Text.Wrap

        color: root.tk.textPrimary

        font.pixelSize: root.tk.fs3
        font.bold: true
    }

    B.ToolButton {
        id: closeButton

        anchors.right: parent.right
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter

        width: 24
        height: 24

        text: "×"

        focusPolicy: Qt.NoFocus

        Accessible.name: "关闭通知"

        contentItem: Text {
            text: closeButton.text

            color: root.tk.textSecondary
            font.pixelSize: root.tk.fs4

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }

        background: Rectangle {
            color: closeButton.hovered
                   ? root.tk.bgRaised
                   : "transparent"

            radius: width / 2
        }

        onClicked: root.dismiss()
    }
}
