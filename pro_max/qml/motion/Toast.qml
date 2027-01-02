import QtQuick
import QtQuick.Controls.Basic as B

// 通知条：中性表面 + 3px 语义色侧条；入场只滑 10px，不使用回弹。
Rectangle {
    id: root

    required property Motion motion
    required property string message
    required property string kind
    required property int lifetime

    readonly property var tk: motion.tokens
    readonly property color accentColor: {
        switch (kind) {
        case "success": return tk.ok
        case "warning": return tk.warn
        case "error": return tk.danger
        default: return tk.accent
        }
    }

    readonly property string symbol: {
        switch (kind) {
        case "success": return "✓"
        case "warning": return "!"
        case "error": return "×"
        default: return "i"
        }
    }

    property bool dismissing: false
    property bool completed: false
    property real offsetY: 0
    property bool hovered: hoverHandler.hovered

    signal closed()

    implicitWidth: 440
    implicitHeight: Math.max(48, body.implicitHeight + 22)
    height: implicitHeight
    radius: tk.radiusMenu || tk.rad2
    color: tk.surfaceRaised
    // 毛玻璃 Toast：玻璃渐变 + 亮边 + 顶边高光（老 token 字典缺玻璃字段时回退）。
    gradient: Gradient {
        GradientStop { position: 0.0; color: root.tk.glassPaneTop || root.tk.surfaceRaised }
        GradientStop { position: 1.0; color: root.tk.glassPaneBottom || root.tk.surfaceRaised }
    }
    border.width: 1
    border.color: root.tk.glassBorder || root.tk.borderSubtle

    // 顶边 1px 受光刻线：跟随配色的材质高光。
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.leftMargin: root.radius
        anchors.rightMargin: root.radius
        height: 1
        color: root.tk.glassHighlight || root.tk.edgeLight || root.tk.transparent
        opacity: 0.9
    }

    transform: Translate { y: root.offsetY }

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
        entrance.stop()
        leave.stop()
        closed()
    }

    Component.onCompleted: {
        if (motion.animated) {
            opacity = 0
            offsetY = -10
            entrance.start()
        }
        timeout.start()
    }

    HoverHandler {
        id: hoverHandler
        onHoveredChanged: {
            if (root.dismissing || root.completed)
                return
            if (hovered)
                timeout.stop()
            else
                timeout.restart()
        }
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
            duration: root.motion.stateMs
            easing.type: Easing.OutCubic
        }
        NumberAnimation {
            target: root
            property: "offsetY"
            to: 0
            duration: root.motion.enterMs
            easing.type: Easing.OutCubic
        }
    }

    ParallelAnimation {
        id: leave
        NumberAnimation {
            target: root
            property: "opacity"
            to: 0
            duration: root.motion.exitMs
            easing.type: Easing.InCubic
        }
        NumberAnimation {
            target: root
            property: "offsetY"
            to: -6
            duration: root.motion.exitMs
            easing.type: Easing.InCubic
        }
        onFinished: root.complete()
    }

    Connections {
        target: root.motion
        function settleForNoMotion() {
            if (root.motion.animated)
                return
            entrance.stop()
            leave.stop()
            if (root.dismissing)
                root.complete()
            else {
                root.opacity = 1
                root.offsetY = 0
            }
        }
        function onReduceMotionChanged() { settleForNoMotion() }
        function onAnimatedChanged() { settleForNoMotion() }
    }

    Rectangle {
        id: accentBar
        anchors.left: parent.left
        anchors.leftMargin: 1
        anchors.top: parent.top
        anchors.topMargin: 10
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 10
        width: 3
        radius: 1.5
        color: root.accentColor
    }

    Rectangle {
        id: iconBadge
        anchors.left: accentBar.right
        anchors.leftMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        width: 20
        height: 20
        radius: 10
        color: Qt.rgba(root.accentColor.r, root.accentColor.g,
                       root.accentColor.b, 0.14)
        Text {
            anchors.centerIn: parent
            text: root.symbol
            color: root.accentColor
            font.pixelSize: 12
            font.bold: true
        }
    }

    Text {
        id: body
        anchors.left: iconBadge.right
        anchors.leftMargin: 10
        anchors.right: closeButton.left
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        text: root.message
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        color: root.tk.textPrimary
        font.pixelSize: root.tk.fs3
        font.weight: Font.Medium
    }

    B.ToolButton {
        id: closeButton
        anchors.right: parent.right
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        width: 28
        height: 28
        hoverEnabled: true
        focusPolicy: Qt.StrongFocus
        Accessible.name: qsTr("关闭通知")
        background: Rectangle {
            radius: root.tk.radiusCtl || root.tk.rad1
            color: closeButton.hovered ? root.tk.surfaceHover
                                         : root.tk.transparent
            border.width: closeButton.visualFocus ? 1 : 0
            border.color: root.tk.focus
        }
        contentItem: Text {
            text: "×"
            color: closeButton.hovered ? root.tk.textPrimary
                                        : root.tk.textTertiary
            font.pixelSize: 16
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        onClicked: root.dismiss()
    }
}
