.pragma library
.import "Ink.js" as Ink

var WINDOWS = [
    [0, 8, "谷时充电 1", true, "↓"],
    [8, 11, "峰时放电 1", false, "↑"],
    [11, 13, "谷时充电 2", true, "↓"],
    [15, 23, "峰时放电 2", false, "↑"]
]

var CURVE_PARAMS = [
    [1.00, 0.07, 0.0],
    [0.78, 0.05, 1.4],
    [0.90, 0.10, 2.7],
    [1.02, 0.12, 4.0],
    [0.70, 0.06, 5.3],
    [0.66, 0.05, 1.9]
]

function rgb(r, g, b) {
    return Ink.rgba(r, g, b, 1)
}

function palette(date, springFestival) {
    var month = date.getMonth() + 1
    var day = date.getDate()

    var themes = [
        [
            [147, 197, 253],
            [120, 175, 240],
            [80, 150, 235],
            [90, 160, 230],
            [140, 185, 242],
            [180, 205, 250]
        ],
        [
            [130, 210, 180],
            [80, 195, 160],
            [50, 175, 140],
            [100, 200, 170],
            [150, 215, 190],
            [180, 225, 205]
        ],
        [
            [180, 150, 220],
            [140, 110, 210],
            [110, 80, 200],
            [160, 130, 215],
            [190, 165, 225],
            [210, 195, 235]
        ]
    ]

    var index = (
        date.getFullYear() * 372
        + month * 31
        + day
    ) % 3

    var raw = themes[index]

    var amber = [
        rgb(251, 191, 36),
        rgb(200, 220, 100),
        rgb(255, 200, 100)
    ][index]

    var violation = [
        rgb(20, 60, 120),
        rgb(20, 80, 60),
        rgb(80, 40, 120)
    ][index]

    var charge = rgb(5, 150, 105)
    var discharge = rgb(220, 38, 38)

    if (month === 10 && day >= 1 && day <= 7) {
        raw = [
            [220, 50, 50],
            [240, 120, 40],
            [255, 180, 30],
            [240, 120, 40],
            [220, 50, 50],
            [200, 30, 30]
        ]

        charge = rgb(220, 150, 30)
        discharge = rgb(220, 50, 40)

        amber = rgb(255, 200, 40)
        violation = rgb(180, 40, 30)

    } else if (springFestival) {
        raw = [
            [200, 30, 30],
            [220, 80, 30],
            [240, 150, 40],
            [255, 180, 50],
            [220, 80, 30],
            [180, 20, 20]
        ]

        charge = rgb(200, 60, 30)
        discharge = rgb(240, 130, 40)

        amber = rgb(255, 190, 30)
        violation = rgb(160, 30, 25)
    }

    var colors = []

    for (var i = 0; i < raw.length; ++i) {
        colors.push(
            rgb(raw[i][0], raw[i][1], raw[i][2])
        )
    }

    return {
        curves: colors,

        amber: amber,
        violation: violation,

        charge: charge,
        discharge: discharge,

        chargeFill: rgb(7, 24, 20),
        dischargeFill: rgb(27, 13, 20)
    }
}

function baseLoad(t) {
    var p

    if (t < 0.21)
        return 0.10 + 0.03 * Math.sin(t / 0.21 * Math.PI)

    if (t < 0.33) {
        p = (t - 0.21) / 0.12
        return 0.12 + 0.66 * Math.pow(p, 0.6)
    }

    if (t < 0.50) {
        p = (t - 0.33) / 0.17
        return 0.78 + 0.12 * Math.sin(p * Math.PI)
    }

    if (t < 0.62) {
        p = (t - 0.50) / 0.12
        return 0.83 - 0.06 * Math.sin(p * Math.PI * 0.5)
    }

    if (t < 0.75) {
        p = (t - 0.62) / 0.13
        return 0.77 - 0.13 * p
    }

    p = (t - 0.75) / 0.25

    return 0.64 - 0.54 * Math.pow(p, 1.1)
}

function createScene(seed, particleBudget, springFestival, date) {
    var random = Ink.randomSource(seed)

    var scene = {
        curves: [],
        peaks: [],
        violations: [],

        particles: [],
        pulses: [],
        currentColors: [],

        palette: palette(date || new Date(), springFestival)
    }

    for (var ci = 0; ci < CURVE_PARAMS.length; ++ci) {
        var params = CURVE_PARAMS[ci]

        var scale = params[0]
        var noise = params[1]
        var phase = params[2]

        var chaosBase = 0.3 + random() * 0.4
        var amplitude = 0.1 + random() * 0.3

        var curve = []
        var peak = 0
        var peakIndex = 0

        var violations = []
        var start = -1

        for (var i = 0; i < 96; ++i) {
            var u = i / 96

            var b = baseLoad(u) * scale

            b += noise * Math.sin(u * 24 + phase) * 0.13
            b += noise * Math.sin(u * 41 + phase * 1.7) * 0.07
            b += noise * Math.sin(u * 72 + phase * 3.1) * 0.04
            b += noise * Math.sin(u * 120 + phase * 5.4) * 0.02
            b += noise * Math.sin(u * 195 + phase * 8.1) * 0.01

            b = Ink.clamp(b, 0.03, 1)

            var chaos = chaosBase
                      + amplitude * Math.sin(u * 37 + random()) * 0.7
                      + amplitude * Math.sin(u * 83 + random()) * 0.3

            curve.push({
                u: u,
                load: b,
                chaos: chaos
            })

            if (b > peak) {
                peak = b
                peakIndex = i
            }

            if (b > 0.72 && start < 0) {
                start = Math.max(0, i - 1)
            } else if (b <= 0.72 && start >= 0) {
                violations.push([start, i])
                start = -1
            }
        }

        if (start >= 0)
            violations.push([start, 95])

        scene.curves.push(curve)
        scene.peaks.push(peakIndex)
        scene.violations.push(violations)
    }

    var pool = [
        rgb(91, 155, 213),
        rgb(224, 168, 80),
        rgb(100, 200, 150),
        rgb(180, 130, 220),
        rgb(240, 200, 100),
        rgb(100, 200, 220),
        rgb(220, 120, 140),
        rgb(140, 200, 240)
    ]

    for (i = pool.length - 1; i > 0; --i) {
        var k = Math.floor(random() * (i + 1))

        var swap = pool[i]
        pool[i] = pool[k]
        pool[k] = swap
    }

    for (ci = 0; ci < 6; ++ci) {
        var speed = 0.25 + random() * 0.30
        var n = ci === 0 ? 5 : 4

        scene.currentColors.push(pool[ci])

        for (var j = 0; j < n; ++j) {
            scene.pulses.push({
                curve: ci,

                phase: j / n,
                speed: speed,

                color: pool[ci]
            })
        }
    }

    var count = Ink.clamp(
        Math.floor(particleBudget),
        0,
        36
    )

    for (i = 0; i < count; ++i) {
        var windowIndex = Math.floor(random() * 4)

        var win = WINDOWS[windowIndex]

        scene.particles.push({
            windowIndex: windowIndex,

            u: (win[0] + random() * (win[1] - win[0])) / 24,

            v: random(),

            vx: random() * 0.4 - 0.2,
            vy: win[3] ? -0.6 : 0.6,

            phase: random() * Math.PI * 2
        })
    }

    return scene
}

function outCubic(p) {
    p = Ink.unit(p)
    return 1 - Math.pow(1 - p, 3)
}

function inOutCubic(p) {
    p = Ink.unit(p)

    return p < 0.5
         ? 4 * p * p * p
         : 1 - Math.pow(-2 * p + 2, 3) / 2
}

function inOutQuad(p) {
    p = Ink.unit(p)

    return p < 0.5
         ? 2 * p * p
         : 1 - Math.pow(-2 * p + 2, 2) / 2
}

function outBack(p) {
    p = Ink.unit(p)

    var c = 1.70158
    var q = p - 1

    return 1 + (c + 1) * q * q * q + c * q * q
}

function segmentState(ms, index) {
    var elapsed = ms - 3481 - index * 700

    return {
        left: outCubic(elapsed / 150),
        right: outCubic((elapsed - 150) / 150),
        fill: inOutQuad((elapsed - 300) / 200)
    }
}

function timeline(ms) {
    var states = []

    var soc = 0.12
    var charging = true

    for (var i = 0; i < 4; ++i) {
        var segment = segmentState(ms, i)

        states.push(segment)

        if (segment.fill > 0.01) {
            var window = WINDOWS[i]

            var hours = window[1] - window[0]
            var delta = segment.fill * hours * 0.10

            soc += window[3] ? delta : -delta
            charging = window[3]
        }
    }

    return {
        seconds: ms / 1000,

        grid: outCubic((ms - 501) / 500),
        environment: outCubic((ms - 501) / 600),

        reveal: inOutCubic((ms - 1181) / 2300),

        peak: outBack((ms - 2981) / 500),

        chaos: 1 - Ink.unit((ms - 1500) / 3000),

        title1: inOutQuad((ms - 6081) / 500),
        title2: inOutQuad((ms - 6701) / 600),
        subtitle: outCubic((ms - 7301) / 500),

        segments: states,

        soc: Ink.clamp(soc, 0.05, 0.95),
        charging: charging
    }
}

function geometry(w, h) {
    var margin = Math.min(w, h) * 0.06

    return {
        left: margin,
        right: w - margin,

        span: w - margin * 2,

        top: h * 0.10,
        bottom: h * 0.62,

        height: h * 0.52,

        demandY: h * 0.10 + 0.28 * h * 0.52
    }
}

function dashed(ctx, x1, y1, x2, y2, dash, gap, color, width) {
    var dx = x2 - x1
    var dy = y2 - y1

    var length = Math.sqrt(dx * dx + dy * dy)

    if (length <= 0)
        return

    ctx.beginPath()

    for (var i = 0; i < length; i += dash + gap) {
        var a = i / length
        var b = Math.min(length, i + dash) / length

        ctx.moveTo(x1 + dx * a, y1 + dy * a)
        ctx.lineTo(x1 + dx * b, y1 + dy * b)
    }

    ctx.strokeStyle = color
    ctx.lineWidth = width

    ctx.stroke()
}

function drawEnvironment(ctx, w, h, g, state, scene) {
    var gridAlpha = state.grid
                  * Math.max(0.55, 1 - state.title1 * 0.45)

    var i

    for (i = 0; i <= 4; ++i) {
        var y = g.top + g.height * i / 4

        dashed(
            ctx,
            g.left, y,
            g.right, y,

            3, 16,

            Ink.rgba(20, 30, 42, gridAlpha),
            0.5
        )
    }

    for (i = 1; i <= 3; ++i) {
        var x = g.left + g.span * i / 4

        dashed(
            ctx,
            x, g.top,
            x, g.bottom,

            2, 20,

            Ink.rgba(20, 30, 42, gridAlpha * 0.25),
            0.5
        )
    }

    var dim = Math.max(0.25, 1 - state.title1 * 0.75)

    for (i = 0; i < WINDOWS.length; ++i) {
        var win = WINDOWS[i]
        var seg = state.segments[i]

        var x1 = g.left + g.span * win[0] / 24
        var x2 = g.left + g.span * win[1] / 24

        var border = win[3]
                   ? scene.palette.charge
                   : scene.palette.discharge

        var fill = win[3]
                 ? scene.palette.chargeFill
                 : scene.palette.dischargeFill

        if (seg.left > 0) {
            Ink.line(
                ctx,
                x1, 0,
                x1, h * seg.left,
                Ink.alpha(border, dim),
                2
            )
        }

        if (seg.right > 0) {
            Ink.line(
                ctx,
                x2, h,
                x2, h * (1 - seg.right),
                Ink.alpha(border, dim),
                2
            )
        }

        if (seg.fill > 0.02 && x2 - x1 > 4) {
            var fillHeight = h * seg.fill

            var gradient = ctx.createLinearGradient(
                0, 0,
                0, Math.min(10, fillHeight)
            )

            gradient.addColorStop(0, Ink.alpha(fill, 0))
            gradient.addColorStop(1, Ink.alpha(fill, dim))

            ctx.fillStyle = gradient

            ctx.fillRect(
                x1 + 2,
                0,
                x2 - x1 - 4,
                fillHeight
            )
        }
    }

    if (state.reveal > 0.01) {
        dashed(
            ctx,
            g.left, g.demandY,
            g.left + g.span * state.reveal, g.demandY,

            8, 5,

            scene.palette.amber,
            1
        )
    }
}

function drawCurves(ctx, g, state, scene) {
    if (state.reveal < 0.005)
        return

    var chaos = state.chaos * state.chaos

    for (var ci = 0; ci < scene.curves.length; ++ci) {
        var curve = scene.curves[ci]

        var reveal = Ink.unit(
            (state.reveal - ci * 0.09) / 0.55
        )

        if (reveal <= 0.01)
            continue

        var count = Math.max(
            2,
            Math.floor(reveal * curve.length)
        )

        var color = scene.palette.curves[ci]

        var i
        var p
        var x
        var y

        // 镜像倒影
        ctx.beginPath()

        for (i = 0; i < count; ++i) {
            p = curve[i]

            x = g.left + p.u * g.span
            y = g.bottom + 16 + p.load * g.height * 0.55

            if (i === 0)
                ctx.moveTo(x, y)
            else
                ctx.lineTo(x, y)
        }

        ctx.strokeStyle = Ink.alpha(
            color,
            8 / 255 * reveal
        )

        ctx.lineWidth = 1
        ctx.stroke()

        // 混沌曲线向实际负荷数据收敛。
        ctx.beginPath()
        ctx.moveTo(g.left, g.bottom)

        for (i = 0; i < count; ++i) {
            p = curve[i]

            x = g.left + p.u * g.span

            var normalY = 1 - p.load

            var mixed = normalY
                      + (p.chaos - normalY) * chaos

            y = g.top + mixed * g.height

            ctx.lineTo(x, y)
        }

        ctx.lineTo(x, g.bottom)
        ctx.closePath()

        var fill = ctx.createLinearGradient(
            0, g.top,
            0, g.bottom
        )

        fill.addColorStop(
            0,
            Ink.alpha(color, 10 / 255 * reveal)
        )

        fill.addColorStop(
            0.6,
            Ink.alpha(color, 5 / 255 * reveal)
        )

        fill.addColorStop(
            1,
            Ink.alpha(color, 0)
        )

        ctx.fillStyle = fill
        ctx.fill()

        // 需量越限区域
        if (state.peak > 0.35 && reveal >= 0.95) {
            var ranges = scene.violations[ci]

            for (var vi = 0; vi < ranges.length; ++vi) {
                var first = ranges[vi][0]
                var last = Math.min(
                    ranges[vi][1],
                    count - 1
                )

                if (first >= last)
                    continue

                ctx.beginPath()

                ctx.moveTo(
                    g.left + curve[first].u * g.span,
                    g.demandY
                )

                for (i = first; i <= last; ++i) {
                    p = curve[i]

                    ctx.lineTo(
                        g.left + p.u * g.span,
                        Math.min(
                            g.bottom - p.load * g.height,
                            g.demandY
                        )
                    )
                }

                ctx.lineTo(
                    g.left + curve[last].u * g.span,
                    g.demandY
                )

                ctx.closePath()

                ctx.fillStyle = Ink.alpha(
                    scene.palette.violation,
                    55 / 255
                    * Ink.unit((state.peak - 0.35) / 0.65)
                )

                ctx.fill()
            }
        }

        // 主负荷曲线
        ctx.beginPath()

        for (i = 0; i < count; ++i) {
            p = curve[i]

            x = g.left + p.u * g.span
            y = g.bottom - p.load * g.height

            if (i === 0)
                ctx.moveTo(x, y)
            else
                ctx.lineTo(x, y)
        }

        ctx.lineWidth = 1.2
        ctx.lineJoin = "round"

        ctx.strokeStyle = Ink.alpha(
            color,
            (190 + 65 * reveal) / 255
        )

        ctx.stroke()

        // 曲线前端的三个光点
        for (var j = 1; j <= 3; ++j) {
            var back = curve[Math.max(0, count - 1 - j * 2)]

            Ink.dot(
                ctx,
                g.left + back.u * g.span,
                g.bottom - back.load * g.height,

                1 + (4 - j) * 0.3,

                Ink.alpha(
                    color,
                    (4 - j) * 28 / 255 * reveal
                )
            )
        }

        var pulse = 130 + 125 * Math.sin(
            state.seconds * 5 + ci
        )

        Ink.dot(
            ctx,
            x, y,
            2.2,
            Ink.alpha(color, pulse / 255)
        )

        // 峰值菱形
        if (state.peak > 0.01 && reveal >= 0.92) {
            var peak = curve[scene.peaks[ci]]

            var amount = Ink.unit(
                (reveal - 0.92) / 0.08 * state.peak
            )

            var px = g.left + peak.u * g.span
            var py = g.bottom - peak.load * g.height

            var size = 2.8 + amount * 1.2

            Ink.arc(
                ctx,
                px, py,
                size + amount * 5,
                360,
                Ink.alpha(color, (1 - amount) * 65 / 255),
                0.8
            )

            ctx.beginPath()

            ctx.moveTo(px, py - size)
            ctx.lineTo(px + size, py)
            ctx.lineTo(px, py + size)
            ctx.lineTo(px - size, py)

            ctx.closePath()

            ctx.fillStyle = Ink.alpha(
                color,
                amount * 180 / 255
            )

            ctx.fill()
        }
    }
}

function pulsePoint(curve, t, g) {
    var index = Ink.unit(t) * (curve.length - 1)

    var i = Math.min(
        curve.length - 2,
        Math.floor(index)
    )

    var amount = index - i

    var a = curve[i]
    var b = curve[i + 1]

    return {
        x: g.left
           + (a.u + (b.u - a.u) * amount) * g.span,

        y: g.bottom
           - (a.load + (b.load - a.load) * amount) * g.height
    }
}

function drawEnergy(ctx, g, state, scene) {
    if (state.reveal < 0.6)
        return

    var reveal = Ink.unit(
        (state.reveal - 0.6) / 0.4
    )

    for (var i = 0; i < scene.pulses.length; ++i) {
        var pulse = scene.pulses[i]

        var curve = scene.curves[pulse.curve]

        var maxT = Ink.unit(
            (state.reveal - pulse.curve * 0.09) / 0.55
        )

        if (maxT <= 0.01)
            continue

        var t = (
            pulse.phase
            + pulse.speed * state.seconds
        ) % maxT

        var flicker = 0.94
                    + 0.12 * Math.sin(
                        state.seconds * 18 + t * 40
                    )

        var alpha = Ink.unit(
            160 / 255 * reveal * flicker
        )

        var point = pulsePoint(curve, t, g)

        Ink.halo(
            ctx,
            point.x, point.y,
            5,
            pulse.color,
            alpha
        )

        var prev = point

        for (var j = 1; j <= 6; ++j) {
            var tailT = t - j * 0.01

            if (tailT < 0)
                break

            var tail = pulsePoint(curve, tailT, g)

            var dx = tail.x - prev.x
            var dy = tail.y - prev.y

            // 不允许在曲线尖角处跨段拉直线。
            if (dx * dx + dy * dy > 225)
                break

            Ink.line(
                ctx,
                prev.x, prev.y,
                tail.x, tail.y,

                Ink.alpha(
                    pulse.color,
                    alpha * (7 - j) / 7
                ),

                2 * (7 - j) / 6
            )

            prev = tail
        }

        Ink.dot(
            ctx,
            point.x, point.y,
            1.2,
            Ink.rgba(255, 255, 255, alpha)
        )
    }
}

function drawParticles(ctx, w, h, g, state, scene) {
    for (var i = 0; i < scene.particles.length; ++i) {
        var pt = scene.particles[i]

        var segment = state.segments[pt.windowIndex]

        if (segment.fill <= 0.01)
            continue

        var win = WINDOWS[pt.windowIndex]

        var x = g.left
              + pt.u * g.span
              + pt.vx * state.seconds * 12

        var y = g.top
              + pt.v * g.height
              + pt.vy * state.seconds * 10

        if (y < 0 || y > h * segment.fill)
            continue

        var life = 0.3
                 + 0.3 * Math.sin(
                     state.seconds * 3 + pt.phase
                 )

        if (life < 0.05)
            continue

        var alpha = 200 / 255
                  * life
                  * (1 - life / 0.6)

        var color = win[3]
                  ? scene.palette.charge
                  : scene.palette.discharge

        var radius = 1 + life * 2

        Ink.dot(
            ctx,
            x - pt.vx,
            y - pt.vy,
            radius * 0.3,
            Ink.alpha(color, alpha / 2)
        )

        Ink.dot(
            ctx,
            x - pt.vx * 2,
            y - pt.vy * 2,
            radius * 0.2,
            Ink.alpha(color, alpha / 3)
        )

        Ink.halo(
            ctx,
            x, y,
            radius * 2.5,
            color,
            alpha
        )

        Ink.dot(
            ctx,
            x, y,
            radius * 0.5,
            Ink.alpha(color, alpha)
        )
    }
}

function paint(ctx, w, h, state, scene, particlesEnabled) {
    Ink.clear(ctx, w, h)

    if (!scene || w <= 0 || h <= 0)
        return

    var g = geometry(w, h)

    drawEnvironment(ctx, w, h, g, state, scene)
    drawCurves(ctx, g, state, scene)

    if (particlesEnabled) {
        drawEnergy(ctx, g, state, scene)
        drawParticles(ctx, w, h, g, state, scene)
    }
}
