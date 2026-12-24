import QtQuick
import "Ink.js" as Ink

Stage {
    id: root

    property string phase: "idle"

    property int ticket: 0

    property bool externalProgress: true

    property real percentage: 0
    property real displayedPercentage: 0

    property real stageTime: 0
    property real totalTime: 0

    property real buildAngle: 0
    property real backgroundAlpha: 0
    property real dissolve: 0

    property var ambient: []

    readonly property real ringRadius:
        Math.max(24, Math.min(width, height) * 0.12)

    readonly property string stageText: {
        if (percentage >= 100)
            return "✨ 准备完成"

        if (phase === "build_ring")
            return "🔧 正在构建..."

        if (percentage < 25)
            return "📂 正在解析文件结构..."

        if (percentage < 50)
            return "🔗 匹配列映射关系..."

        if (percentage < 80)
            return "📊 生成预览数据..."

        return "🎨 渲染图表中..."
    }

    function generateAmbient() {
        var random = Ink.randomSource(7)
        var result = []

        for (var i = 0; i < 20; ++i) {
            result.push({
                x: random(),
                y: random(),
                r: 0.5 + random(),
                vx: (random() - 0.5) * 36,
                vy: (random() - 0.5) * 36,
                alpha: 20 + random() * 60
            })
        }

        ambient = result
    }

    function start(useExternalProgress) {
        if (live)
            return -1

        ++ticket

        externalProgress = useExternalProgress !== false

        percentage = 0
        displayedPercentage = 0

        totalTime = 0
        stageTime = 0

        dissolve = 0

        phase = motion.animated
              ? "fade_in"
              : "progress"

        backgroundAlpha = motion.animated ? 0 : 200 / 255
        buildAngle = motion.animated ? 0 : 360

        generateAmbient()

        launch()

        graph.requestPaint()

        var current = ticket

        if (!externalProgress && !motion.animated) {
            Qt.callLater(function() {
                root.report(current, 100)
            })
        }

        return current
    }

    function report(operation, value) {
        if (!live
                || ending
                || operation !== ticket
                || phase === "dissolve") {
            return false
        }

        var p = Number(value)

        if (!isFinite(p))
            return false

        percentage = Math.max(
            percentage,
            Ink.clamp(p, 0, 100)
        )

        if (!motion.animated) {
            displayedPercentage = percentage
            graph.requestPaint()
        }

        if (percentage >= 100) {
            displayedPercentage = 100
            buildAngle = 360

            if (!motion.animated) {
                settle(true)
            } else {
                phase = "dissolve"
                stageTime = 0
                dissolve = 0
            }
        }

        return true
    }

    function fail(operation) {
        if (live && operation === ticket)
            cancel()
    }

    function advance(dt) {
        totalTime += dt
        stageTime += dt

        switch (phase) {
        case "fade_in":
            backgroundAlpha = Ink.unit(stageTime / 0.5)
                            * 200 / 255

            if (stageTime >= 0.5) {
                backgroundAlpha = 200 / 255
                phase = "build_ring"
                stageTime = 0
            }
            break

        case "build_ring":
            buildAngle = 360 * Ink.unit(stageTime / 0.8)

            if (stageTime >= 0.85) {
                buildAngle = 360
                phase = "progress"
                stageTime = 0
            }
            break

        case "progress":
            if (!externalProgress) {
                report(
                    ticket,
                    Math.min(100, percentage + dt * 100 / 3)
                )
            }

            var factor = 1 - Math.pow(0.88, dt / 0.016)

            displayedPercentage +=
                (percentage - displayedPercentage) * factor

            break

        case "dissolve":
            dissolve = Ink.unit(stageTime / 0.6)

            if (stageTime >= 0.65) {
                settle(true)
                return
            }
            break
        }

        graph.requestPaint()
    }

    FrameAnimation {
        running: root.live
                 && !root.ending
                 && root.visible
                 && root.motion.animated

        onTriggered: root.advance(Math.min(frameTime, 0.1))
    }

    Connections {
        target: root.motion

        function onReduceMotionChanged() {
            if (!root.live || !root.motion.reduceMotion)
                return

            if (root.percentage >= 100
                    || !root.externalProgress) {
                root.percentage = 100
                root.displayedPercentage = 100
                root.settle(true)
                return
            }

            root.phase = "progress"

            root.backgroundAlpha = 200 / 255
            root.buildAngle = 360

            root.displayedPercentage = root.percentage

            graph.requestPaint()
        }
    }

    onClosed: {
        phase = "idle"
        ambient = []
    }

    Rectangle {
        anchors.fill: parent

        color: "black"

        opacity: root.backgroundAlpha
                 * (1 - root.dissolve)
    }

    Canvas {
        id: graph

        anchors.fill: parent

        antialiasing: true

        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()

        onPaint: {
            var ctx = getContext("2d")

            Ink.clear(ctx, width, height)

            if (!root.live)
                return

            var cx = width / 2
            var cy = height / 2

            var r = root.ringRadius

            var pen = Math.max(6, r * 0.12)

            var alpha = root.backgroundAlpha
                      * (1 - root.dissolve)

            if (root.phase !== "fade_in"
                    && root.motion.allowParticles) {
                for (var i = 0; i < root.ambient.length; ++i) {
                    var v = root.ambient[i]

                    var px = v.x * width
                           + v.vx * root.totalTime

                    var py = v.y * height
                           + v.vy * root.totalTime

                    px = ((px % width) + width) % width
                    py = ((py % height) + height) % height

                    Ink.dot(
                        ctx, px, py, v.r,
                        Ink.rgba(
                            100, 180, 240,
                            v.alpha / 255 * alpha
                        )
                    )
                }
            }

            Ink.arc(
                ctx,
                cx, cy, r,
                360,
                Ink.rgba(20, 35, 55, 60 / 255 * alpha),
                pen
            )

            Ink.arc(
                ctx,
                cx, cy, r,
                root.buildAngle,
                Ink.rgba(180, 210, 240, 220 / 255 * alpha),
                pen
            )

            var angle = root.displayedPercentage * 3.6

            if (angle > 0.5) {
                var gradient = ctx.createLinearGradient(
                    cx - r, cy - r,
                    cx + r, cy + r
                )

                gradient.addColorStop(
                    0,
                    Ink.rgba(60, 180, 255, 0.90 * alpha)
                )

                gradient.addColorStop(
                    0.5,
                    Ink.rgba(40, 140, 230, 0.82 * alpha)
                )

                gradient.addColorStop(
                    1,
                    Ink.rgba(30, 100, 200, 0.75 * alpha)
                )

                Ink.arc(
                    ctx,
                    cx, cy, r,
                    angle,
                    gradient,
                    pen + 2
                )

                if (root.motion.animated) {
                    var pulse = 0.5
                              + 0.5 * Math.sin(root.totalTime * 3)

                    Ink.arc(
                        ctx,
                        cx, cy, r + 12,
                        angle,
                        Ink.rgba(
                            80, 180, 250,
                            40 / 255 * pulse * alpha
                        ),
                        pen + 8
                    )
                }
            }

            if (root.motion.animated && angle > 20) {
                var speed = 60 + root.percentage * 1.5
                var base = -90 + root.totalTime * speed

                for (var j = 0; j < 4; ++j) {
                    var rad = (base - j * 18) * Math.PI / 180

                    Ink.dot(
                        ctx,
                        cx + r * Math.cos(rad),
                        cy + r * Math.sin(rad),
                        2.2 - j * 0.4,
                        Ink.rgba(
                            140, 210, 255,
                            120 / 255 * alpha / (j + 1)
                        )
                    )
                }
            }

            if (root.phase === "dissolve") {
                var expansion = r
                    + Math.max(width, height)
                    * 0.8
                    * root.dissolve

                Ink.arc(
                    ctx,
                    cx, cy,
                    expansion,
                    360,
                    Ink.rgba(
                        100, 200, 255,
                        60 / 255
                        * Math.pow(1 - root.dissolve, 2)
                    ),
                    2
                )
            }
        }
    }

    Text {
        anchors.centerIn: parent

        text: Math.floor(root.percentage) + "%"

        font.pixelSize: Math.max(
            root.tk.fs4,
            root.ringRadius * 0.32
        )

        font.bold: true

        color: "#C8E6FF"

        opacity: (1 - root.dissolve)
                 * Math.min(1, root.backgroundAlpha * 2)
    }

    Text {
        anchors.horizontalCenter: parent.horizontalCenter

        y: parent.height / 2 + root.ringRadius + 20

        text: root.stageText

        font.pixelSize: root.tk.fs3

        color: "#82AAD2"

        opacity: (1 - root.dissolve)
                 * Math.min(1, root.backgroundAlpha * 2)
    }
}
