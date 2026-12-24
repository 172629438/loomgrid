import QtQuick
import QtQuick.Window
import QtQuick.Controls
import "Ink.js" as Ink

Stage {
    id: root

    property var steps: [
        {
            widgetName: "file_list",

            title: "拖放文件",

            description:
                "将Excel/CSV文件拖入此处\n"
                + "支持批量处理，自动识别格式",

            position: "bottom",
            icon: "📂"
        },
        {
            widgetName: "start_btn",

            title: "开始处理",

            description:
                "点击后自动完成：\n"
                + "列映射→数据扫描→预览设置→批量生成",

            position: "top",
            icon: "▶️"
        },
        {
            widgetName: "settings_btn",

            title: "系统设置",

            description:
                "调整并行线程数、主题切换、\n"
                + "日志目录、动画开关等",

            position: "bottom",
            icon: "⚙️"
        },
        {
            widgetName: "output_dir_edit",

            title: "输出目录",

            description:
                "所有图表和报告将保存在此目录\n"
                + "可按表号自动创建子文件夹",

            position: "bottom",
            icon: "📁"
        }
    ]

    property var targets: ({})

    property int currentStep: 0

    readonly property var step:
        currentStep >= 0 && currentStep < steps.length
        ? steps[currentStep]
        : null

    readonly property Item currentTarget:
        step && targets
        ? targets[step.widgetName] || null
        : null

    property rect oldRect: Qt.rect(0, 0, 0, 0)
    property rect destinationRect: Qt.rect(0, 0, 0, 0)

    property real travel: 1
    property real pulse: 0.6

    property bool skipped: false

    readonly property var hostWindow:
        parent ? parent.Window.window : null

    readonly property bool hostActive:
        !hostWindow || hostWindow.active

    readonly property bool hasTarget:
        destinationRect.width > 0
        && destinationRect.height > 0

    readonly property rect hole: {
        var a = oldRect
        var b = destinationRect

        if (a.width <= 0 || a.height <= 0)
            return b

        if (b.width <= 0 || b.height <= 0)
            return b

        var t = travel

        return Qt.rect(
            a.x + (b.x - a.x) * t,
            a.y + (b.y - a.y) * t,
            a.width + (b.width - a.width) * t,
            a.height + (b.height - a.height) * t
        )
    }

    function showTourGuide(items) {
        if (live || motion.tourOwner || steps.length === 0)
            return false

        motion.tourOwner = root

        targets = items || {}

        currentStep = 0
        skipped = false

        oldRect = Qt.rect(0, 0, 0, 0)
        destinationRect = Qt.rect(0, 0, 0, 0)

        travel = motion.animated ? 0 : 1

        if (!launch()) {
            motion.tourOwner = null
            return false
        }

        Qt.callLater(function() {
            if (!root.live)
                return

            root.refreshTarget()

            if (root.motion.animated)
                travelAnim.restart()
        })

        return true
    }

    function targetGeometry() {
        var item = currentTarget

        if (!item
                || !item.visible
                || item.opacity <= 0
                || item.width <= 0
                || item.height <= 0) {
            return Qt.rect(0, 0, 0, 0)
        }

        if (item.Window.window !== hostWindow)
            return Qt.rect(0, 0, 0, 0)

        var rect = item.mapToItem(
            scene,
            0,
            0,
            item.width,
            item.height
        )

        var left = rect.x - 6
        var top = rect.y - 6

        var right = rect.x + rect.width + 6
        var bottom = rect.y + rect.height + 6

        // 考虑 Flickable、ScrollView 等祖先的裁切范围。
        var ancestor = item.parent

        while (ancestor) {
            if (!ancestor.visible || ancestor.opacity <= 0)
                return Qt.rect(0, 0, 0, 0)

            if (ancestor.clip) {
                var clipRect = ancestor.mapToItem(
                    scene,
                    0,
                    0,
                    ancestor.width,
                    ancestor.height
                )

                left = Math.max(left, clipRect.x)
                top = Math.max(top, clipRect.y)

                right = Math.min(
                    right,
                    clipRect.x + clipRect.width
                )

                bottom = Math.min(
                    bottom,
                    clipRect.y + clipRect.height
                )
            }

            ancestor = ancestor.parent
        }

        left = Ink.clamp(left, 0, scene.width)
        right = Ink.clamp(right, 0, scene.width)

        top = Ink.clamp(top, 0, scene.height)
        bottom = Ink.clamp(bottom, 0, scene.height)

        if (right <= left || bottom <= top)
            return Qt.rect(0, 0, 0, 0)

        return Qt.rect(
            left,
            top,
            right - left,
            bottom - top
        )
    }

    function refreshTarget() {
        if (!live || !hostActive)
            return

        var next = targetGeometry()

        if (destinationRect.x !== next.x
                || destinationRect.y !== next.y
                || destinationRect.width !== next.width
                || destinationRect.height !== next.height) {
            destinationRect = next
        }
    }

    function nextStep() {
        if (!live || ending)
            return

        if (motion.animated && travel < 1)
            return

        if (currentStep + 1 >= steps.length) {
            settle(true)
            return
        }

        oldRect = hole

        ++currentStep

        travel = motion.animated ? 0 : 1

        refreshTarget()

        if (motion.animated)
            travelAnim.restart()
    }

    function skip() {
        if (!live || ending)
            return

        skipped = true

        settle(true)
    }

    onTapped: function(px, py) {
        if (px >= scene.width - 130
                && py >= 6
                && py <= 52) {
            skip()
        } else {
            nextStep()
        }
    }

    onKeyInput: function(key) {
        if (key === Qt.Key_Escape)
            skip()
        else
            nextStep()
    }

    onHostActiveChanged: {
        if (live && hostActive) {
            Qt.callLater(function() {
                if (root.live && root.hostActive) {
                    root.refreshTarget()
                    root.contentItem.forceActiveFocus()
                }
            })
        }
    }

    onClosed: {
        travelAnim.stop()

        if (motion.tourOwner === root)
            motion.tourOwner = null

        targets = ({})
    }

    Component.onDestruction: {
        if (motion && motion.tourOwner === root)
            motion.tourOwner = null
    }

    Timer {
        // 不逐帧递归查找目标；只刷新当前引用的几何位置。
        interval: 100
        repeat: true

        running: root.live
                 && root.visible
                 && root.hostActive

        onTriggered: root.refreshTarget()
    }

    NumberAnimation {
        id: travelAnim

        target: root
        property: "travel"

        from: 0
        to: 1

        duration: root.motion.d2

        easing.type: Easing.Linear
    }

    SequentialAnimation {
        running: root.live
                 && root.hostActive
                 && root.hasTarget
                 && root.motion.animated

        loops: Animation.Infinite

        NumberAnimation {
            target: root
            property: "pulse"

            from: 0.2
            to: 1

            duration: 1000
            easing.type: Easing.InOutSine
        }

        NumberAnimation {
            target: root
            property: "pulse"

            from: 1
            to: 0.2

            duration: 1000
            easing.type: Easing.InOutSine
        }
    }

    Connections {
        target: root.motion

        function onReduceMotionChanged() {
            if (!root.motion.reduceMotion)
                return

            travelAnim.stop()

            root.travel = 1
            root.pulse = 0.6
        }
    }

    Item {
        id: scene

        anchors.fill: parent

        visible: root.hostActive

        readonly property real leftEdge:
            root.hasTarget ? root.hole.x : 0

        readonly property real topEdge:
            root.hasTarget ? root.hole.y : 0

        readonly property real rightEdge:
            root.hasTarget
            ? root.hole.x + root.hole.width
            : 0

        readonly property real bottomEdge:
            root.hasTarget
            ? root.hole.y + root.hole.height
            : 0

        readonly property color maskColor: Qt.rgba(
            0,
            0,
            0,
            180 / 255 * Math.min(1, root.travel * 2)
        )

        onWidthChanged: {
            if (root.live)
                Qt.callLater(root.refreshTarget)
        }

        onHeightChanged: {
            if (root.live)
                Qt.callLater(root.refreshTarget)
        }

        // 上
        Rectangle {
            x: 0
            y: 0

            width: parent.width
            height: scene.topEdge

            color: scene.maskColor
        }

        // 下；无目标时该矩形覆盖整个窗口。
        Rectangle {
            x: 0
            y: scene.bottomEdge

            width: parent.width
            height: Math.max(
                0,
                parent.height - scene.bottomEdge
            )

            color: scene.maskColor
        }

        // 左
        Rectangle {
            x: 0
            y: scene.topEdge

            width: scene.leftEdge

            height: Math.max(
                0,
                scene.bottomEdge - scene.topEdge
            )

            color: scene.maskColor
        }

        // 右
        Rectangle {
            x: scene.rightEdge
            y: scene.topEdge

            width: Math.max(
                0,
                parent.width - scene.rightEdge
            )

            height: Math.max(
                0,
                scene.bottomEdge - scene.topEdge
            )

            color: scene.maskColor
        }

        // 外圈呼吸光
        Rectangle {
            visible: root.hasTarget

            x: root.hole.x - 2
            y: root.hole.y - 2

            width: root.hole.width + 4
            height: root.hole.height + 4

            radius: root.tk.rad2

            color: "transparent"

            border.width: 4
            border.color: root.tk.accent

            opacity: (80 + 80 * root.pulse) / 255
        }

        // 主高亮边框
        Rectangle {
            visible: root.hasTarget

            x: root.hole.x
            y: root.hole.y

            width: root.hole.width
            height: root.hole.height

            radius: root.tk.rad2

            color: "transparent"

            border.width: 2
            border.color: root.tk.accent
        }

        Text {
            x: 20
            y: 14

            text: "第 "
                  + (root.currentStep + 1)
                  + "/"
                  + root.steps.length
                  + " 步"

            font.pixelSize: root.tk.fs3

            color: "#B4FFFFFF"
        }

        Text {
            anchors.right: parent.right
            anchors.rightMargin: 20

            y: 14

            text: "跳过导览 →"

            font.pixelSize: root.tk.fs3

            color: "#DFFFFFFF"
        }

        Rectangle {
            id: arrow

            visible: root.hasTarget

            width: 13
            height: 13

            rotation: 45

            color: root.tk.accent

            x: {
                var cx = root.hole.x + root.hole.width / 2

                if (tip.side === "right")
                    return tip.x - width / 2

                if (tip.side === "left")
                    return tip.x + tip.width - width / 2

                return Ink.clamp(
                    cx,
                    tip.x + 12,
                    tip.x + tip.width - 12
                ) - width / 2
            }

            y: {
                var cy = root.hole.y + root.hole.height / 2

                if (tip.side === "bottom")
                    return tip.y - height / 2

                if (tip.side === "top")
                    return tip.y + tip.height - height / 2

                return Ink.clamp(
                    cy,
                    tip.y + 12,
                    tip.y + tip.height - 12
                ) - height / 2
            }
        }

        Rectangle {
            id: tip

            readonly property string side: {
                if (!root.hasTarget || !root.step)
                    return "center"

                var preferred = root.step.position

                if (preferred === "bottom"
                        && root.hole.y
                           + root.hole.height
                           + height + 22 > scene.height
                        && root.hole.y > height + 62) {
                    return "top"
                }

                if (preferred === "top"
                        && root.hole.y < height + 62
                        && scene.height
                           - root.hole.y
                           - root.hole.height > height + 22) {
                    return "bottom"
                }

                return preferred
            }

            width: Math.max(
                0,
                Math.min(
                    scene.width - 20,
                    root.hasTarget ? 380 : 400
                )
            )

            height: Math.max(
                root.hasTarget ? 88 : 120,
                content.implicitHeight + 28
            )

            x: {
                var x0 = (scene.width - width) / 2

                if (root.hasTarget) {
                    if (side === "right") {
                        x0 = root.hole.x + root.hole.width + 12

                    } else if (side === "left") {
                        x0 = root.hole.x - width - 12

                    } else {
                        x0 = root.hole.x
                           + (root.hole.width - width) / 2
                    }
                }

                return Math.max(
                    10,
                    Math.min(scene.width - width - 10, x0)
                )
            }

            y: {
                var y0 = (scene.height - height) / 2

                if (root.hasTarget) {
                    if (side === "bottom") {
                        y0 = root.hole.y + root.hole.height + 12

                    } else if (side === "top") {
                        y0 = root.hole.y - height - 12

                    } else {
                        y0 = root.hole.y
                           + (root.hole.height - height) / 2
                    }
                }

                return Math.max(
                    50,
                    Math.min(scene.height - height - 10, y0)
                )
            }

            radius: root.tk.rad3

            color: root.hasTarget
                   ? root.tk.accent
                   : root.tk.bgPanel

            border.width: root.hasTarget ? 0 : 1
            border.color: root.tk.accent

            gradient: root.hasTarget ? tipGradient : null

            Gradient {
                id: tipGradient

                GradientStop {
                    position: 0
                    color: root.tk.accent
                }

                GradientStop {
                    position: 1
                    color: Qt.darker(root.tk.accent, 1.12)
                }
            }

            Column {
                id: content

                anchors.centerIn: parent

                width: parent.width - 28

                spacing: 6

                Text {
                    width: parent.width

                    text: root.step
                          ? root.step.icon + " " + root.step.title
                          : ""

                    font.pixelSize: root.tk.fs4
                    font.bold: true

                    color: root.hasTarget
                           ? root.tk.accentInk
                           : root.tk.textPrimary

                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap

                    textFormat: Text.PlainText
                }

                Text {
                    width: parent.width

                    text: root.step
                          ? root.step.description
                          : ""

                    font.pixelSize: root.tk.fs3

                    color: root.hasTarget
                           ? root.tk.accentInk
                           : root.tk.textSecondary

                    opacity: root.hasTarget ? 0.88 : 1

                    horizontalAlignment: Text.AlignHCenter

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                }
            }
        }
    }
}
