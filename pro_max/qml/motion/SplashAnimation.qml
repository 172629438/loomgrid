import QtQuick
import QtQuick.Window
import "Splash.js" as Splash

Window {
    id: root

    required property Motion motion

    readonly property var tk: motion.tokens

    property string productTitle: "储能负荷曲线工具"
    property string editionTitle: "Pro Max · 双引擎储能分析平台"
    property string subtitle: "大规模电力数据批量处理与储能分析"

    // 可由现有业务层注入，不新增 chinese_calendar 依赖。
    property bool springFestival: false

    // 允许注入固定种子，便于截图对拍。
    property int seed: 0

    // 上限仍由 Splash.js 限制为 36。
    property int particleBudget: 24

    property bool running: false
    property bool leaving: false

    property real elapsedMs: 0
    property real paintAccumulator: 0

    property var scene: null
    property var frame: Splash.timeline(0)

    readonly property int totalDuration: 11001

    readonly property real renderingScale: Math.max(
        1,
        width / 1600,
        height / 900
    )

    signal finished()

    transientParent: null

    flags: Qt.FramelessWindowHint
           | Qt.WindowStaysOnTopHint

    visible: false

    color: "#060A12"
    opacity: 0

    function startAnimation() {
        if (running)
            return false

        running = true
        leaving = false

        elapsedMs = 0
        paintAccumulator = 0

        opacity = 0

        if (!motion.animated) {
            complete()
            return true
        }

        scene = Splash.createScene(
            seed || Math.floor(Math.random() * 2147483646) + 1,
            motion.allowParticles ? particleBudget : 0,
            springFestival,
            new Date()
        )

        frame = Splash.timeline(0)

        showFullScreen()
        requestActivate()

        inputRoot.forceActiveFocus()

        graph.requestPaint()

        return true
    }

    function getCurveColors() {
        if (scene)
            return scene.currentColors.slice()

        return [
            Qt.rgba(91 / 255, 155 / 255, 213 / 255, 1),
            Qt.rgba(224 / 255, 168 / 255, 80 / 255, 1),
            Qt.rgba(100 / 255, 200 / 255, 150 / 255, 1)
        ]
    }

    function finishEarly() {
        if (!running || leaving)
            return

        leaving = true

        if (!motion.animated || opacity <= 0.01) {
            complete()
            return
        }

        skipFade.start()
    }

    function complete() {
        if (!running)
            return

        running = false
        leaving = false

        skipFade.stop()

        hide()

        opacity = 0

        finished()
    }

    function tick(dt) {
        if (!running || leaving)
            return

        elapsedMs += dt * 1000
        paintAccumulator += dt

        if (elapsedMs >= totalDuration) {
            complete()
            return
        }

        if (elapsedMs < 500) {
            opacity = (
                1 - Math.cos(Math.PI * elapsedMs / 500)
            ) / 2

        } else if (elapsedMs > 10001) {
            var out = (elapsedMs - 10001) / 1000

            opacity = 1 - Math.sin(
                Math.min(1, out) * Math.PI / 2
            )

        } else {
            opacity = 1
        }

        // Canvas 叙事层 30fps；
        // 窗口淡入淡出仍由显示帧驱动。
        if (paintAccumulator >= 1 / 30) {
            paintAccumulator %= 1 / 30

            frame = Splash.timeline(elapsedMs)

            graph.requestPaint()
        }
    }

    onClosing: function(event) {
        if (running) {
            event.accepted = false
            complete()
        }
    }

    FrameAnimation {
        running: root.running
                 && root.visible
                 && !root.leaving

        onTriggered: root.tick(frameTime)
    }

    NumberAnimation {
        id: skipFade

        target: root
        property: "opacity"

        to: 0

        duration: root.motion.ms(300)

        easing.type: Easing.OutCubic

        onFinished: root.complete()
    }

    Connections {
        target: root.motion

        function onReduceMotionChanged() {
            if (root.running && root.motion.reduceMotion)
                root.complete()
        }

        function onAllowParticlesChanged() {
            if (root.running)
                graph.requestPaint()
        }
    }

    Item {
        id: inputRoot

        anchors.fill: parent

        focus: true

        Keys.onPressed: function(event) {
            event.accepted = true

            root.finishEarly()
        }

        Rectangle {
            anchors.fill: parent

            gradient: Gradient {
                GradientStop {
                    position: 0
                    color: "#060A12"
                }

                GradientStop {
                    position: 0.5
                    color: "#080E17"
                }

                GradientStop {
                    position: 1
                    color: "#060A12"
                }
            }
        }

        Canvas {
            id: graph

            anchors.centerIn: parent

            width: Math.ceil(
                parent.width / root.renderingScale
            )

            height: Math.ceil(
                parent.height / root.renderingScale
            )

            scale: root.renderingScale

            smooth: true
            antialiasing: true

            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()

            onPaint: {
                Splash.paint(
                    getContext("2d"),

                    width,
                    height,

                    root.frame,
                    root.scene,

                    root.motion.allowParticles
                )
            }
        }

        Repeater {
            model: 4

            delegate: Text {
                required property int index

                readonly property var segment:
                    root.frame.segments[index]

                readonly property var data:
                    Splash.WINDOWS[index]

                readonly property real margin:
                    Math.min(inputRoot.width, inputRoot.height) * 0.06

                readonly property real span:
                    inputRoot.width - margin * 2

                readonly property real regionWidth:
                    (data[1] - data[0]) / 24 * span

                visible: root.scene !== null
                         && segment.fill > 0.5
                         && regionWidth > 50

                x: margin
                   + (data[0] + data[1]) / 48 * span
                   - width / 2

                y: data[3]
                   ? inputRoot.height * 0.10 - height - 12
                   : inputRoot.height * 0.62 + 8

                text: data[4] + " " + data[2]

                color: !root.scene
                       ? "transparent"
                       : data[3]
                         ? root.scene.palette.charge
                         : root.scene.palette.discharge

                font.pixelSize: root.tk.fs1
                font.bold: true

                opacity: Math.max(
                    0,
                    Math.min(1, (segment.fill - 0.5) / 0.3)
                ) * 160 / 255
            }
        }

        Text {
            anchors.right: parent.right

            anchors.rightMargin:
                Math.min(parent.width, parent.height) * 0.06 + 4

            y: parent.height * (0.10 + 0.28 * 0.52)
               - height - 5

            visible: root.frame.reveal > 0.01

            text: "需量阈值"

            font.pixelSize: root.tk.fs1
            font.bold: true

            color: root.scene
                   ? root.scene.palette.amber
                   : "#FBBF24"

            opacity: Math.max(
                0,
                Math.min(
                    1,
                    (root.frame.environment - 0.55) / 0.45
                )
            ) * 180 / 255
        }

        // 左上角电池
        Item {
            x: 16
            y: 14

            width: 60
            height: 14

            Rectangle {
                id: battery

                width: 20
                height: 11

                radius: 2

                color: "#5008101C"

                border.width: 1
                border.color: "#8264A0DC"
            }

            Rectangle {
                x: 20
                y: 3

                width: 3
                height: 5

                color: "#648CBEE6"
            }

            Rectangle {
                x: 2
                y: 2

                width: 16 * root.frame.soc
                height: 7

                radius: 1

                gradient: Gradient {
                    orientation: Gradient.Horizontal

                    GradientStop {
                        position: 0
                        color: "#465B9BD5"
                    }

                    GradientStop {
                        position: 1
                        color: "#A08DCDFF"
                    }
                }

                Rectangle {
                    anchors.top: parent.top
                    anchors.right: parent.right

                    visible: parent.width > 6

                    width: parent.width / 3
                    height: 1

                    color: "#32FFFFFF"
                }
            }

            Text {
                x: 30
                y: -2

                text: root.frame.charging ? "⚡↑" : "⚡↓"

                color: "#82C8DCFA"

                font.pixelSize: root.tk.fs1
                font.bold: true
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter

            y: parent.height * 0.52
               - height
               + (1 - root.frame.title1) * 4

            visible: root.frame.title1 > 0.01

            text: root.productTitle

            color: "white"

            font.pixelSize: root.tk.fs8
            font.bold: true

            opacity: (100 + root.frame.title1 * 155) / 255

            style: Text.Raised
            styleColor: "#B4000000"
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter

            y: parent.height * 0.59 - height

            text: root.editionTitle

            color: "#F8FAFC"

            font.pixelSize: root.tk.fs5

            opacity: root.frame.title2 * 240 / 255
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter

            y: parent.height * 0.66 - height

            text: root.subtitle

            color: "#6E788C"

            font.pixelSize: root.tk.fs3

            opacity: root.frame.subtitle * 200 / 255
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter

            y: parent.height * 0.88

            visible: root.elapsedMs >= 2000

            text: root.elapsedMs < 5000
                  ? "正在初始化渲染引擎..."
                  : "正在准备工作区..."

            color: "#788CAA"

            font.pixelSize: root.tk.fs2

            opacity: 0.6
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter

            y: parent.height * 0.92

            visible: root.elapsedMs >= 500

            text: "按任意键或点击跳过"

            color: "#788296"

            font.pixelSize: root.tk.fs3

            opacity: 0.72
        }

        MouseArea {
            anchors.fill: parent

            acceptedButtons: Qt.AllButtons

            onPressed: root.finishEarly()
        }
    }
}
