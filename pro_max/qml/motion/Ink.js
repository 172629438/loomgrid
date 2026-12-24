.pragma library

function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v))
}

function unit(v) {
    return clamp(v, 0, 1)
}

function rgba(r, g, b, a) {
    return Qt.rgba(
        clamp(r / 255, 0, 1),
        clamp(g / 255, 0, 1),
        clamp(b / 255, 0, 1),
        unit(a)
    )
}

function alpha(color, a) {
    return Qt.rgba(color.r, color.g, color.b, unit(a))
}

function clear(ctx, w, h) {
    ctx.reset()
    ctx.clearRect(0, 0, w, h)
}

function rounded(ctx, x, y, w, h, radius) {
    var r = Math.max(0, Math.min(radius, w / 2, h / 2))

    ctx.beginPath()
    ctx.moveTo(x + r, y)
    ctx.lineTo(x + w - r, y)
    ctx.quadraticCurveTo(x + w, y, x + w, y + r)
    ctx.lineTo(x + w, y + h - r)
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h)
    ctx.lineTo(x + r, y + h)
    ctx.quadraticCurveTo(x, y + h, x, y + h - r)
    ctx.lineTo(x, y + r)
    ctx.quadraticCurveTo(x, y, x + r, y)
    ctx.closePath()
}

function dot(ctx, x, y, r, color) {
    if (r <= 0)
        return

    ctx.beginPath()
    ctx.arc(x, y, r, 0, Math.PI * 2, false)
    ctx.fillStyle = color
    ctx.fill()
}

function halo(ctx, x, y, r, color, opacity) {
    if (r <= 0 || opacity <= 0)
        return

    var gradient = ctx.createRadialGradient(x, y, 0, x, y, r)

    gradient.addColorStop(0, alpha(color, opacity))
    gradient.addColorStop(0.45, alpha(color, opacity * 0.48))
    gradient.addColorStop(1, alpha(color, 0))

    dot(ctx, x, y, r, gradient)
}

function line(ctx, x1, y1, x2, y2, color, width) {
    ctx.beginPath()
    ctx.moveTo(x1, y1)
    ctx.lineTo(x2, y2)
    ctx.strokeStyle = color
    ctx.lineWidth = width
    ctx.lineCap = "round"
    ctx.stroke()
}

function arc(ctx, x, y, r, angle, color, width) {
    if (angle <= 0 || r <= 0)
        return

    ctx.beginPath()
    ctx.arc(
        x, y, r,
        -Math.PI / 2,
        -Math.PI / 2 + Math.min(360, angle) * Math.PI / 180,
        false
    )

    ctx.strokeStyle = color
    ctx.lineWidth = width
    ctx.lineCap = "round"
    ctx.stroke()
}

// 确定性随机数：用于蓝图和环境粒子，对拍时可复现。
// 仅用于视觉装饰。
function randomSource(seed) {
    var state = seed >>> 0

    return function() {
        state = (Math.imul(1664525, state) + 1013904223) >>> 0
        return state / 4294967296
    }
}
