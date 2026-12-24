import QtQuick
import "Ink.js" as Ink

Stage {
    id: root

    property real elapsed: 0

    property var nodes: []
    property var edges: []

    property var curveColors: []

    readonly property real progress:
        Ink.unit(elapsed / 2.5)

    readonly property real fade:
        Ink.unit((elapsed - 4.5) / 0.5)

    readonly property string phase:
        !live
        ? "idle"
        : elapsed < 2.5
          ? "build"
          : elapsed < 4.5
            ? "pause"
            : "fade"

    function buildCrystal() {
        var random = Ink.randomSource(42)

        var n = []
        var e = []

        for (var i = 0; i < 6; ++i) {
            var angle = Math.PI * 2 * i / 6 - Math.PI / 6

            n.push({
                x: Math.cos(angle),
                y: Math.sin(angle),
                r: 3,
                layer: 0
            })
        }

        n.push({
            x: 0,
            y: 0,
            r: 4,
            layer: 0
        })

        for (i = 0; i < 6; ++i)
            e.push({ a: i, b: (i + 1) % 6, layer: 0 })

        for (i = 0; i < 6; ++i)
            e.push({ a: 6, b: i, layer: 0 })

        for (i = 0; i < 12; ++i) {
            angle = Math.PI * 2 * i / 12

            var distance = 1.45 + (random() - 0.5) * 0.16

            n.push({
                x: distance * Math.cos(angle),
                y: distance * Math.sin(angle),
                r: 2,
                layer: 1
            })
        }

        for (i = 0; i < 12; ++i) {
            e.push({
                a: 7 + i,
                b: Math.floor(i / 2),
                layer: 1
            })
        }

        for (i = 0; i < 12; i += 3) {
            e.push({
                a: 7 + i,
                b: 7 + (i + 1) % 12,
                layer: 1
            })
        }

        nodes = n
        edges = e
    }

    function start(colors) {
        if (live)
            return false

        if (!motion.animated) {
            finished()
            return true
        }

        curveColors = colors || []
        elapsed = 0

        buildCrystal()

        launch()
        diagram.requestPaint()

        return true
    }

    FrameAnimation {
        running: root.live
                 && root.visible
                 && !root.ending
                 && root.motion.animated

        onTriggered: {
            root.elapsed += Math.min(frameTime, 0.1)

            if (root.elapsed >= 5) {
                root.settle(true)
                return
            }

            // 停留阶段晶体构图不再变化，不重绘 Canvas。
            if (root.elapsed <= 2.5)
                diagram.requestPaint()
        }
    }

    Connections {
        target: root.motion

        function onReduceMotionChanged() {
            if (root.motion.reduceMotion && root.live)
                root.settle(true)
        }
    }

    Item {
        anchors.fill: parent

        opacity: 1 - root.fade

        Rectangle {
            anchors.fill: parent

            gradient: Gradient {
                GradientStop {
                    position: 0
                    color: "#03060E"
                }

                GradientStop {
                    position: 0.5
                    color: "#060A16"
                }

                GradientStop {
                    position: 1
                    color: "#03060E"
                }
            }
        }

        Canvas {
            id: diagram

            anchors.fill: parent
            antialiasing: true

            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()

            onPaint: {
                var ctx = getContext("2d")

                Ink.clear(ctx, width, height)

                var t = root.progress

                var cx = width / 2
                var cy = height / 2

                var radius = Math.min(width, height) * 0.25

                var step = Math.max(
                    1,
                    Math.floor(Math.min(width, height) / 16)
                )

                var gridColor = Ink.rgba(15, 25, 45, 30 / 255)

                for (var gx = 0; gx < width; gx += step) {
                    Ink.line(
                        ctx,
                        gx, 0,
                        gx, height,
                        gridColor,
                        0.5
                    )
                }

                for (var gy = 0; gy < height; gy += step) {
                    Ink.line(
                        ctx,
                        0, gy,
                        width, gy,
                        gridColor,
                        0.5
                    )
                }

                for (var i = 0; i < root.edges.length; ++i) {
                    var edge = root.edges[i]

                    var start = 0.05
                              + edge.layer * 0.1
                              + i * 0.01

                    var amount = Ink.unit((t - start) / 0.4)

                    if (amount <= 0)
                        continue

                    // 对应 Ultra 的 **0.6 再 **0.7。
                    var ease = Math.pow(amount, 0.42)

                    var na = root.nodes[edge.a]
                    var nb = root.nodes[edge.b]

                    var ax = cx + na.x * radius
                    var ay = cy + na.y * radius

                    var bx = cx + nb.x * radius
                    var by = cy + nb.y * radius

                    Ink.line(
                        ctx,
                        ax, ay,
                        ax + (bx - ax) * ease,
                        ay + (by - ay) * ease,
                        Ink.rgba(
                            70, 160, 230,
                            180 / 255 * (1 - ease * 0.5)
                        ),
                        1 + edge.layer * 0.3
                    )
                }

                var glowColor = Ink.rgba(100, 200, 255, 1)

                for (i = 0; i < root.nodes.length; ++i) {
                    var node = root.nodes[i]

                    var nt = Ink.unit(
                        (t - 0.02
                         - node.layer * 0.1
                         - i * 0.02) / 0.3
                    )

                    if (nt <= 0)
                        continue

                    nt = Math.sqrt(nt)

                    var x = cx + node.x * radius
                    var y = cy + node.y * radius

                    var r = node.r * (0.3 + 0.7 * nt)
                    var alpha = 200 / 255 * nt

                    var c = glowColor

                    if (root.curveColors.length > 0) {
                        c = root.curveColors[
                            i % root.curveColors.length
                        ]
                    }

                    Ink.halo(ctx, x, y, r * 3, c, alpha)

                    Ink.dot(
                        ctx,
                        x, y, r,
                        Ink.rgba(180, 220, 255, alpha)
                    )

                    if (nt > 0.65) {
                        var echo = Ink.unit((nt - 0.65) / 0.15)

                        Ink.halo(
                            ctx,
                            x, y,
                            r * 1.8,
                            c,
                            alpha * 0.3 * echo
                        )
                    }
                }

                var active = Math.floor(8 * t)
                var startX = (width - 8 * 16) / 2
                var dotY = height * 0.80

                for (i = 0; i < 8; ++i) {
                    var dotX = startX + i * 16

                    if (i < active) {
                        Ink.halo(
                            ctx,
                            dotX, dotY,
                            5,
                            glowColor,
                            200 / 255
                        )

                        Ink.dot(
                            ctx,
                            dotX, dotY,
                            2,
                            Ink.rgba(180, 225, 255, 200 / 255)
                        )
                    } else {
                        Ink.dot(
                            ctx,
                            dotX, dotY,
                            1.5,
                            Ink.rgba(20, 35, 55, 80 / 255)
                        )
                    }
                }
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter

            y: parent.height / 2 - height * 1.5

            text: "正在启动储能分析引擎"

            font.pixelSize: root.tk.fs5

            color: "#A0D2F5"

            opacity: Ink.unit(
                (root.progress - 0.3) / 0.5
            )

            style: Text.Outline
            styleColor: "#403C8CC8"
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter

            y: parent.height * 0.87 - height

            visible: root.phase === "pause"

            text: "电网连接完成"

            font.pixelSize: root.tk.fs3

            color: "#78DCA0"

            opacity: {
                var t = Math.max(0, root.elapsed - 2.5)

                var pulse = 0.6
                          + 0.4 * Math.sin(t * 3)
                          + 0.06 * Math.sin(t * 6 + 0.8)

                return Ink.unit(
                    pulse
                    * 220 / 255
                    * Ink.unit((t + 0.3) / 0.8)
                )
            }
        }
    }
}
