import QtQuick
import "Ink.js" as Ink

Item {
    id: root

    required property Motion motion

    readonly property var tk: motion.tokens

    property bool playing: false
    property string mode: "assembly"

    property rect targetRect: Qt.rect(0, 0, 0, 0)
    property real speedMultiplier: 1

    property var particlesData: []

    readonly property int particleCount: particlesData.length

    signal finished()
    signal interrupted()

    anchors.fill: parent

    // 纯视觉层，不接受任何鼠标/键盘事件。
    enabled: false

    function countForRect(rect) {
        var area = Math.max(0, rect.width * rect.height)

        return Math.max(
            25,
            Math.min(
                motion.particleLimit,
                Math.floor(area / 10000)
            )
        )
    }

    function cancel() {
        var wasPlaying = playing

        playing = false
        particlesData = []

        if (wasPlaying)
            interrupted()
    }

    function startAssembly(rect, color) {
        start("assembly", rect, color || tk.accent)
    }

    function startDisassembly(rect, color) {
        start("disassembly", rect, color || tk.accent)
    }

    function start(kind, rect, color) {
        cancel()

        if (!motion.allowParticles
                || width <= 0
                || height <= 0
                || rect.width <= 0
                || rect.height <= 0) {
            finished()
            return
        }

        mode = kind
        targetRect = rect

        var diagonal = Math.sqrt(
            rect.width * rect.width
            + rect.height * rect.height
        )

        speedMultiplier = Ink.clamp(
            1400 / Math.max(diagonal, 200),
            1,
            4
        )

        var count = countForRect(rect)
        var output = []

        for (var i = 0; i < count; ++i) {
            var assembly = kind === "assembly"

            var x = assembly
                  ? Math.random() * width
                  : rect.x + Math.random() * rect.width

            var y = assembly
                  ? Math.random() * height
                  : rect.y + Math.random() * rect.height

            var life = assembly
                     ? 0.8 + Math.random() * 1.2
                     : 0.5 + Math.random()

            var c = color

            if (!assembly) {
                var variation = (Math.random() - 0.5) * 0.14

                c = Qt.rgba(
                    Ink.unit(color.r + variation),
                    Ink.unit(color.g + variation),
                    Ink.unit(color.b + variation),
                    1
                )
            }

            output.push({
                x: x,
                y: y,

                vx: assembly
                    ? Math.random() * 200 - 100
                    : Math.random() * 600 - 300,

                vy: assembly
                    ? Math.random() * 200 - 100
                    : Math.random() * 600 - 400,

                life: life,
                maxLife: life,

                size: 1.5 + Math.random() * 2,

                color: c,

                trail: []
            })
        }

        particlesData = output
        playing = true

        surface.requestPaint()
    }

    function advance(dt) {
        var cx = targetRect.x + targetRect.width / 2
        var cy = targetRect.y + targetRect.height / 2

        var assembly = mode === "assembly"

        var data = particlesData
        var alive = []

        for (var i = 0; i < data.length; ++i) {
            var p = data[i]

            p.life -= dt

            if (p.life <= 0)
                continue

            var dx = assembly ? cx - p.x : p.x - cx
            var dy = assembly ? cy - p.y : p.y - cy

            var distance = Math.max(
                1,
                Math.sqrt(dx * dx + dy * dy)
            )

            var force = assembly ? 300 : 400

            p.vx += (dx * force - dy * 80) * dt / distance
            p.vy += (dy * force + dx * 80) * dt / distance

            if (assembly) {
                // 按显示时间缩放扰动，不依赖固定 60Hz。
                var noise = Math.sqrt(dt / 0.016)

                p.vx += (Math.random() * 30 - 15) * noise
                p.vy += (Math.random() * 30 - 15) * noise
            }

            p.vy += 80 * dt

            var damping = Math.max(
                0,
                1 - 0.5 * dt / Math.max(1, p.size)
            )

            p.vx *= damping
            p.vy *= damping

            p.x += p.vx * dt
            p.y += p.vy * dt

            if (p.trail.length >= 5)
                p.trail.shift()

            p.trail.push({ x: p.x, y: p.y })

            alive.push(p)
        }

        particlesData = alive

        if (alive.length === 0) {
            playing = false
            finished()
            return
        }

        surface.requestPaint()
    }

    FrameAnimation {
        running: root.playing
                 && root.visible
                 && root.motion.allowParticles

        onTriggered: {
            var dt = Math.min(frameTime, 0.05)
                   * root.speedMultiplier

            if (dt > 0)
                root.advance(dt)
        }
    }

    Connections {
        target: root.motion

        function onAllowParticlesChanged() {
            if (!root.motion.allowParticles)
                root.cancel()
        }
    }

    onVisibleChanged: {
        if (!visible)
            cancel()
    }

    Canvas {
        id: surface

        anchors.fill: parent

        visible: root.playing
        antialiasing: true

        onPaint: {
            var ctx = getContext("2d")

            Ink.clear(ctx, width, height)

            var data = root.particlesData

            for (var i = 0; i < data.length; ++i) {
                var p = data[i]

                var ratio = Ink.unit(p.life / p.maxLife)

                var color = Qt.rgba(
                    p.color.r * ratio,
                    p.color.g * ratio,
                    p.color.b * ratio,
                    ratio
                )

                for (var j = 1; j < p.trail.length; ++j) {
                    var a = p.trail[j - 1]
                    var b = p.trail[j]

                    Ink.line(
                        ctx,
                        a.x, a.y,
                        b.x, b.y,
                        Ink.alpha(
                            color,
                            (100 / 255) * j / p.trail.length
                        ),
                        Math.max(1, p.size * 0.5)
                    )
                }

                Ink.halo(
                    ctx,
                    p.x,
                    p.y,
                    p.size * 2.5,
                    color,
                    Math.min(1, ratio * 1.5)
                )

                Ink.dot(
                    ctx,
                    p.x,
                    p.y,
                    p.size,
                    color
                )
            }
        }
    }
}
