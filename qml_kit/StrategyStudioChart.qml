pragma ComponentBehavior: Bound

import QtQuick

// 充放策略生成器图表组件（Pro / Pro Max 逐字共用）：
// - 24h 电价时段底色、SOC 曲线、充放状态泳道、SOC 截断告警、边界虚线/填充；
// - 悬停：十字线 + 行高亮 + 内嵌提示（时间 / 充放 / 电价 / SOC）；
// - 拖拽编辑：块体平移（越过中线切换充放）、左右边缘改起止；30 分钟吸附（Ctrl 5 / Shift 60）；
//   跨夜时段不参与拖拽，改由表格编辑。编辑结果通过 periodEdited 交给桥接校验。
Canvas {
    id: chart

    property var analysis: null
    property var rows: []
    property var style: ({})
    property var battery: ({})
    property int selectedIndex: -1
    property int hoverIndex: -1

    signal rowSelected(int index)
    signal rowHovered(int index)
    signal periodEdited(int index, int start, int end, string type, string priceType)
    signal editHint(string text)

    // 拖拽状态：null 或 {index, mode, origin, origStart, origEnd, start, end, type, priceType, flipped}
    property var drag: null
    property int hoverMinute: -1
    property real hoverX: -1
    property real hoverY: -1

    readonly property var owners: buildOwners(rows)
    readonly property real padL: 48
    readonly property real padR: 14
    readonly property real padT: 10
    readonly property real padB: 22
    readonly property real laneH: 30
    readonly property real cw: Math.max(1, width - padL - padR)
    readonly property real socTop: padT + laneH + 12
    readonly property real socH: Math.max(1, height - socTop - padB)
    readonly property string themeSig: String(theme.bg) + "|" + String(theme.accent)
                                      + "|" + String(theme.surfaceInput) + "|" + String(theme.textSecondary)
                                      + "|" + String(theme.textPrimary) + "|" + String(theme.textTertiary)
                                      + "|" + String(theme.warn) + "|" + String(theme.ok) + "|" + String(theme.info)
                                      + "|" + String(theme.danger) + "|" + String(theme.borderSubtle)
                                      + "|" + String(theme.glassPaneTop) + "|" + String(theme.glassBorder)

    onRowsChanged: requestPaint()
    onAnalysisChanged: requestPaint()
    onSelectedIndexChanged: requestPaint()
    onHoverIndexChanged: requestPaint()
    onStyleChanged: requestPaint()
    onThemeSigChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onVisibleChanged: { if (visible) requestPaint() }

    function buildOwners(list) {
        var result = []
        for (var i = 0; i < 1440; ++i)
            result.push(-1)
        if (!list)
            return result
        for (var r = 0; r < list.length; ++r) {
            var row = list[r]
            var s = Number(row.start)
            var e = Number(row.end)
            if (e <= s) {
                for (var m1 = Math.max(0, s); m1 < 1440; ++m1)
                    result[m1] = r
                for (var m2 = 0; m2 < Math.min(e, 1440); ++m2)
                    result[m2] = r
            } else {
                for (var m3 = Math.max(0, s); m3 < Math.min(e, 1440); ++m3)
                    result[m3] = r
            }
        }
        return result
    }

    function xOf(minute) { return padL + minute / 1440 * cw }
    function minuteAt(x) { return Math.max(0, Math.min(1439, Math.floor((x - padL) / cw * 1440))) }
    function rowAtMinute(minute) {
        if (minute < 0 || minute > 1439)
            return null
        var owner = owners[minute]
        return (owner >= 0 && rows && owner < rows.length) ? rows[owner] : null
    }
    function snap(minute, step) { return Math.round(minute / step) * step }
    // 跨夜时段（end <= start）显示成 [start,1440] 与 [0,end] 两段；普通时段一段。
    function segmentsOf(start, end) {
        if (end <= start)
            return [[start, 1440], [0, end]]
        return [[start, end]]
    }

    // 拖拽中的时段是否与其它行重叠（用于预览变红 + 「重叠」提示）
    function dragOverlap(d) {
        if (!d || !rows || d.index < 0)
            return false
        var segs = segmentsOf(d.start, d.end)
        for (var i = 0; i < rows.length; ++i) {
            if (i === d.index)
                continue
            var other = rows[i]
            var osegs = segmentsOf(other.start, other.end)
            for (var a = 0; a < segs.length; ++a) {
                for (var b = 0; b < osegs.length; ++b) {
                    if (segs[a][0] < osegs[b][1] && osegs[b][0] < segs[a][1])
                        return true
                }
            }
        }
        return false
    }
    function stepFor(modifiers) {
        if (modifiers & Qt.ShiftModifier)
            return 60
        if (modifiers & Qt.ControlModifier)
            return 5
        return 30
    }
    function priceColor(key) {
        if (key === "spike")
            return theme.danger
        if (key === "peak")
            return theme.warn
        if (key === "valley")
            return theme.ok
        if (key === "deep_valley")
            return theme.info
        return theme.accent
    }

    // ------------------------------------------------------------------
    // 交互：悬停 / 拖拽
    // ------------------------------------------------------------------

    function beginPress(x, y, modifiers) {
        var minute = minuteAt(x)
        var row = rowAtMinute(minute)
        if (!row) {
            rowSelected(-1)
            drag = null
            return
        }
        rowSelected(row.index)
        var mode = "move"
        if (row.overnight) {
            // 跨夜块拆成两段显示：头段 [0,end) 只有末端可改 end；尾段 [start,1440) 只有起点可改 start。
            if (minute < row.end) {
                if (row.end - minute <= 20)
                    mode = "end"
            } else if (minute - row.start <= 20) {
                mode = "start"
            }
        } else {
            if (minute - row.start <= 20)
                mode = "start"
            else if (row.end - minute <= 20)
                mode = "end"
        }
        drag = {
            index: row.index, mode: mode, origin: minute,
            origStart: row.start, origEnd: row.end,
            start: row.start, end: row.end,
            type: row.type, priceType: row.priceType, flipped: false,
            step: stepFor(modifiers || 0),
        }
        requestPaint()
    }

    // 吸附到相邻时段的边界（容差 15 分钟）；返回 [start, end]。
    function snapToNeighbor(index, mode, start, end, tolerance) {
        var list = rows || []
        var bestD = tolerance + 1
        var bestStart = start
        var bestEnd = end
        for (var j = 0; j < list.length; ++j) {
            if (j === index)
                continue
            var other = list[j]
            if (mode === "start") {
                var dStart = Math.abs(start - other.end)
                if (dStart <= tolerance && dStart < bestD) {
                    bestD = dStart
                    bestStart = other.end
                }
            } else if (mode === "end") {
                var dEnd = Math.abs(end - other.start)
                if (dEnd <= tolerance && dEnd < bestD) {
                    bestD = dEnd
                    bestEnd = other.start
                }
            } else {
                var dLeft = Math.abs(start - other.end)
                if (dLeft <= tolerance && dLeft < bestD) {
                    var shiftLeft = other.end - start
                    if (start + shiftLeft >= 0 && end + shiftLeft <= 1440) {
                        bestD = dLeft
                        bestStart = start + shiftLeft
                        bestEnd = end + shiftLeft
                    }
                }
                var dRight = Math.abs(end - other.start)
                if (dRight <= tolerance && dRight < bestD) {
                    var shiftRight = other.start - end
                    if (start + shiftRight >= 0 && end + shiftRight <= 1440) {
                        bestD = dRight
                        bestStart = start + shiftRight
                        bestEnd = end + shiftRight
                    }
                }
            }
        }
        return [bestStart, bestEnd]
    }

    function updateDrag(x, y, modifiers) {
        if (!drag) {
            updateHover(x, y)
            return
        }
        var d = drag
        var minute = minuteAt(x)
        var step = stepFor(modifiers || 0)
        var ns = d.start
        var ne = d.end
        var flipped = d.flipped
        var overnight = d.origEnd <= d.origStart
        if (d.mode === "move") {
            var duration = d.origEnd - d.origStart
            if (overnight)
                duration += 1440
            var delta = snap(minute - d.origin, step)
            if (!overnight) {
                ns = Math.max(0, Math.min(1440 - duration, d.origStart + delta))
                ne = ns + duration
                var snapped = snapToNeighbor(d.index, "move", ns, ne, 15)
                if (snapped[0] >= 0 && snapped[0] + duration <= 1440) {
                    ns = snapped[0]
                    ne = ns + duration
                }
            } else {
                ns = d.origStart + delta
                ne = d.origEnd + delta
                while (ns < 0) {
                    ns += 1440
                    ne += 1440
                }
                while (ns >= 1440) {
                    ns -= 1440
                    ne -= 1440
                }
            }
            flipped = y < padT + laneH / 2
        } else if (d.mode === "start") {
            ns = snap(d.origStart + (minute - d.origin), step)
            if (overnight) {
                ns = Math.max(d.origEnd + 30, Math.min(1439, ns))
            } else {
                ns = Math.max(0, Math.min(d.origEnd - 30, ns))
                ns = snapToNeighbor(d.index, "start", ns, d.origEnd, 15)[0]
            }
            ne = d.origEnd
        } else {
            ne = snap(d.origEnd + (minute - d.origin), step)
            if (overnight) {
                ne = Math.max(0, Math.min(d.origStart - 30, ne))
            } else {
                ne = Math.max(d.origStart + 30, Math.min(1440, ne))
                ne = snapToNeighbor(d.index, "end", d.origStart, ne, 15)[1]
            }
            ns = d.origStart
        }
        hoverMinute = minute
        hoverX = x
        hoverY = y
        drag = {
            index: d.index, mode: d.mode, origin: d.origin,
            origStart: d.origStart, origEnd: d.origEnd,
            start: ns, end: ne, type: d.type, priceType: d.priceType,
            flipped: flipped, step: d.step,
        }
        requestPaint()
    }

    function endDrag(x, y, modifiers) {
        if (!drag)
            return
        var d = drag
        drag = null
        var changed = d.start !== d.origStart || d.end !== d.origEnd || d.flipped
        if (changed) {
            var type = d.type
            if (d.flipped)
                type = type === "charge" ? "discharge" : "charge"
            periodEdited(d.index, d.start, d.end, type, d.priceType)
        }
        requestPaint()
    }

    function updateHover(x, y) {
        var minute = minuteAt(x)
        var row = rowAtMinute(minute)
        hoverMinute = minute
        hoverX = x
        hoverY = y
        var index = row ? row.index : -1
        if (index !== hoverIndex) {
            hoverIndex = index
            rowHovered(index)
        }
        requestPaint()
    }

    function clearHover() {
        hoverMinute = -1
        hoverX = -1
        hoverY = -1
        if (hoverIndex !== -1) {
            hoverIndex = -1
            rowHovered(-1)
        }
        requestPaint()
    }

    MouseArea {
        id: mouse

        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton
        preventStealing: true

        cursorShape: {
            if (chart.drag)
                return chart.drag.mode === "move" ? Qt.ClosedHandCursor : Qt.SizeHorCursor
            if (chart.hoverIndex >= 0) {
                var row = chart.rowAtMinute(chart.hoverMinute)
                if (row) {
                    var m = chart.hoverMinute
                    if (row.overnight) {
                        // 跨夜块只允许改两头：头段 [0,end) 的末端、尾段 [start,1440) 的起点
                        if ((m < row.end && row.end - m <= 20) || (m >= row.start && m - row.start <= 20))
                            return Qt.SizeHorCursor
                    } else if (m - row.start <= 20 || row.end - m <= 20) {
                        return Qt.SizeHorCursor
                    }
                    return Qt.OpenHandCursor
                }
            }
            return Qt.ArrowCursor
        }

        onPressed: function(event) { chart.beginPress(event.x, event.y, event.modifiers) }
        onPositionChanged: function(event) {
            if (event.buttons & Qt.LeftButton)
                chart.updateDrag(event.x, event.y, event.modifiers)
            else
                chart.updateHover(event.x, event.y)
        }
        onReleased: function(event) { chart.endDrag(event.x, event.y, event.modifiers) }
        onExited: chart.clearHover()
    }

    // ------------------------------------------------------------------
    // 绘制
    // ------------------------------------------------------------------

    onPaint: {
        var ctx = getContext("2d")
        ctx.clearRect(0, 0, width, height)
        var w = width
        var h = height
        if (w <= 0 || h <= 0)
            return
        var data = chart.analysis || ({})
        var soc = data.soc || []
        var states = data.states || []
        var bands = data.priceBands || []
        var warnings = data.warnings || []
        var bat = chart.battery || ({})
        var boundary = chart.style || ({})

        ctx.fillStyle = theme.surfaceInput
        ctx.fillRect(0, 0, w, h)
        if (cw <= 10 || socH <= 10)
            return
        if (!chart.rows || chart.rows.length === 0) {
            ctx.fillStyle = theme.textTertiary
            ctx.font = "13px 'Microsoft YaHei UI'"
            ctx.textAlign = "center"
            ctx.textBaseline = "middle"
            ctx.fillText(qsTr("还没有充放时段：点「＋ 时段」或应用模板 / 按省电价推导"), w / 2, h / 2)
            return
        }

        function ySoc(value) { return chart.socTop + (1 - Math.max(0, Math.min(100, value)) / 100) * chart.socH }
        function bandX(start, end) { return [chart.xOf(start), chart.xOf(end)] }

        // 电价时段底色
        for (var i = 0; i < bands.length; ++i) {
            var band = bands[i]
            ctx.globalAlpha = 0.10
            ctx.fillStyle = chart.priceColor(band.priceType)
            ctx.fillRect(chart.xOf(band.start), chart.padT, chart.xOf(band.end) - chart.xOf(band.start), chart.laneH + 12 + chart.socH)
        }
        ctx.globalAlpha = 1

        // 选中行 / 悬停行的整列高亮
        var rowHighlights = [[chart.hoverIndex, 0.07], [chart.selectedIndex, 0.11]]
        for (var hI = 0; hI < rowHighlights.length; ++hI) {
            var hi = rowHighlights[hI][0]
            if (hi < 0 || !chart.rows || hi >= chart.rows.length)
                continue
            var hr = chart.rows[hi]
            var spans = chart.segmentsOf(hr.start, hr.end)
            ctx.globalAlpha = rowHighlights[hI][1]
            ctx.fillStyle = theme.accent
            for (var sp = 0; sp < spans.length; ++sp) {
                if (spans[sp][1] <= spans[sp][0])
                    continue
                ctx.fillRect(chart.xOf(spans[sp][0]), chart.padT, chart.xOf(spans[sp][1]) - chart.xOf(spans[sp][0]), chart.laneH + 12 + chart.socH)
            }
        }
        ctx.globalAlpha = 1

        // SOC 截断告警区间
        for (var wI = 0; wI < warnings.length; ++wI) {
            var warning = warnings[wI]
            ctx.globalAlpha = 0.22
            ctx.fillStyle = warning.kind === "soc_min" ? theme.danger : theme.warn
            ctx.fillRect(chart.xOf(warning.start), chart.socTop, Math.max(2, chart.xOf(warning.end) - chart.xOf(warning.start)), chart.socH)
        }
        ctx.globalAlpha = 1

        // SOC 网格与刻度
        ctx.font = "11px 'Microsoft YaHei UI'"
        ctx.textAlign = "right"
        ctx.textBaseline = "middle"
        var ticks = [0, 25, 50, 75, 100]
        for (var t = 0; t < ticks.length; ++t) {
            var gy = ySoc(ticks[t])
            ctx.strokeStyle = theme.borderSubtle
            ctx.lineWidth = 1
            ctx.beginPath()
            ctx.moveTo(chart.padL, gy)
            ctx.lineTo(chart.padL + chart.cw, gy)
            ctx.stroke()
            ctx.fillStyle = theme.textTertiary
            ctx.fillText(String(ticks[t]), chart.padL - 6, gy)
        }

        // SOC 上下限虚线
        var limits = [[Number(bat.soc_max), theme.warn], [Number(bat.soc_min), theme.danger]]
        for (var l = 0; l < limits.length; ++l) {
            if (!isFinite(limits[l][0]))
                continue
            ctx.save()
            ctx.setLineDash([4, 4])
            ctx.strokeStyle = limits[l][1]
            ctx.lineWidth = 1
            ctx.beginPath()
            ctx.moveTo(chart.padL, ySoc(limits[l][0]))
            ctx.lineTo(chart.padL + chart.cw, ySoc(limits[l][0]))
            ctx.stroke()
            ctx.restore()
        }

        // 充放状态 step 曲线（上方泳道）
        var midY = chart.padT + chart.laneH / 2
        ctx.strokeStyle = theme.textSecondary
        ctx.lineWidth = 1.5
        ctx.beginPath()
        var prev = null
        var laneTop = chart.padT + 3
        var laneBottom = chart.padT + chart.laneH - 3
        for (var s = 0; s < states.length; ++s) {
            var state = states[s]
            if (state === prev)
                continue
            var sy = state > 0 ? laneTop : (state < 0 ? laneBottom : midY)
            var sx = chart.xOf(s)
            if (prev === null) {
                ctx.moveTo(sx, sy)
            } else {
                var py = prev > 0 ? laneTop : (prev < 0 ? laneBottom : midY)
                ctx.lineTo(sx, py)
                ctx.lineTo(sx, sy)
            }
            prev = state
        }
        if (prev !== null)
            ctx.lineTo(chart.padL + chart.cw, prev > 0 ? laneTop : (prev < 0 ? laneBottom : midY))
        ctx.stroke()

        ctx.fillStyle = theme.textTertiary
        ctx.textAlign = "right"
        ctx.fillText(qsTr("充"), chart.padL - 6, chart.padT + 7)
        ctx.fillText(qsTr("放"), chart.padL - 6, chart.padT + chart.laneH - 7)

        // SOC 曲线
        if (soc.length > 1) {
            ctx.strokeStyle = theme.accent
            ctx.lineWidth = 2
            ctx.beginPath()
            var step = Math.max(1, Math.floor(soc.length / 720))
            for (var k = 0; k < soc.length; k += step) {
                var px = chart.xOf(k)
                var py2 = ySoc(soc[k])
                if (k === 0)
                    ctx.moveTo(px, py2)
                else
                    ctx.lineTo(px, py2)
            }
            var last = soc.length - 1
            ctx.lineTo(chart.xOf(last), ySoc(soc[last]))
            ctx.stroke()
        }

        // 边界样式：状态变化处的虚线 / 填充区
        var lineAlpha = Number(boundary.alpha)
        var fillAlpha = Number(boundary.fill_alpha)
        var lineWidth = Number(boundary.linewidth)
        var fillWidthMin = Number(boundary.fill_width_min) || 3
        var transitions = []
        for (var ti = 1; ti < states.length; ++ti) {
            if (states[ti] !== states[ti - 1])
                transitions.push(ti)
        }
        if (boundary.show_fill === true) {
            ctx.globalAlpha = isFinite(fillAlpha) ? fillAlpha : 0.1
            ctx.fillStyle = theme.accent
            var bandW = Math.max(2, chart.cw * fillWidthMin / 1440)
            for (var fi = 0; fi < transitions.length; ++fi) {
                var fx = chart.xOf(transitions[fi])
                ctx.fillRect(fx - bandW / 2, chart.socTop, bandW, chart.socH)
            }
            ctx.globalAlpha = 1
        }
        if (transitions.length) {
            ctx.save()
            ctx.globalAlpha = isFinite(lineAlpha) ? lineAlpha : 0.6
            ctx.strokeStyle = theme.textSecondary
            ctx.lineWidth = isFinite(lineWidth) ? Math.max(0.5, lineWidth) : 0.8
            ctx.setLineDash([4, 4])
            ctx.beginPath()
            for (var di = 0; di < transitions.length; ++di) {
                var dx = chart.xOf(transitions[di])
                ctx.moveTo(dx, chart.padT + chart.laneH + 4)
                ctx.lineTo(dx, chart.socTop + chart.socH)
            }
            ctx.stroke()
            ctx.restore()
        }

        // 拖拽预览（跨夜按两段画，不能只画一个负宽度矩形）
        var d = chart.drag
        if (d) {
            var dragClash = chart.dragOverlap(d)
            var dragColor = dragClash ? theme.danger : theme.accent
            var dragSegs = chart.segmentsOf(d.start, d.end)
            ctx.fillStyle = dragColor
            ctx.strokeStyle = dragColor
            ctx.lineWidth = 1.5
            for (var dsI = 0; dsI < dragSegs.length; ++dsI) {
                var segStart = dragSegs[dsI][0]
                var segEnd = dragSegs[dsI][1]
                if (segEnd <= segStart)
                    continue
                var sgx0 = chart.xOf(segStart)
                var sgW = Math.max(2, chart.xOf(segEnd) - sgx0)
                ctx.globalAlpha = 0.26
                ctx.fillRect(sgx0, chart.padT, sgW, chart.laneH + 12 + chart.socH)
                ctx.globalAlpha = 0.9
                ctx.strokeRect(sgx0, chart.padT, sgW, chart.laneH + 12 + chart.socH)
            }
            ctx.globalAlpha = 1
            ctx.fillStyle = theme.textPrimary
            ctx.font = "12px 'Microsoft YaHei UI'"
            ctx.textAlign = "left"
            ctx.textBaseline = "top"
            var label = chart.timeText(d.start) + "–" + chart.timeText(d.end) + " " + (d.flipped ? (d.type === "charge" ? qsTr("放电") : qsTr("充电")) : (d.type === "charge" ? qsTr("充电") : qsTr("放电")))
                                     + (dragClash ? qsTr(" · 重叠") : "")
            var anchorX = Math.min(chart.xOf(d.start), chart.xOf(d.end))
            var lx = Math.min(Math.max(anchorX + 6, chart.padL + 2), chart.padL + chart.cw - 130)
            ctx.fillText(label, lx, chart.padT + 2)
        }

        // 拖动时的垂直时间线 + 当前分钟标签
        if (d && chart.hoverMinute >= 0) {
            var guideX = chart.xOf(chart.hoverMinute)
            ctx.save()
            ctx.globalAlpha = 0.8
            ctx.strokeStyle = theme.textPrimary
            ctx.lineWidth = 1
            ctx.setLineDash([3, 3])
            ctx.beginPath()
            ctx.moveTo(guideX, chart.padT)
            ctx.lineTo(guideX, chart.socTop + chart.socH)
            ctx.stroke()
            ctx.restore()
            ctx.fillStyle = theme.textPrimary
            ctx.font = "11px 'Microsoft YaHei UI'"
            ctx.textBaseline = "bottom"
            var guideRight = guideX > chart.padL + chart.cw - 50
            ctx.textAlign = guideRight ? "right" : "left"
            ctx.fillText(chart.timeText(chart.hoverMinute), guideX + (guideRight ? -4 : 4), chart.socTop - 2)
        }

        // 时间轴
        ctx.fillStyle = theme.textTertiary
        ctx.font = "11px 'Microsoft YaHei UI'"
        ctx.textAlign = "center"
        ctx.textBaseline = "top"
        var hours = [0, 6, 12, 18, 24]
        for (var hr = 0; hr < hours.length; ++hr) {
            var tx = chart.xOf(hours[hr] * 60)
            if (hr === hours.length - 1)
                ctx.textAlign = "right"
            else if (hr === 0)
                ctx.textAlign = "left"
            else
                ctx.textAlign = "center"
            ctx.fillText(hours[hr] + ":00", tx, h - chart.padB + 6)
        }

        // 悬停十字线 + 提示框
        if (!d && chart.hoverMinute >= 0) {
            var hx = chart.xOf(chart.hoverMinute)
            ctx.globalAlpha = 0.45
            ctx.strokeStyle = theme.textTertiary
            ctx.lineWidth = 1
            ctx.beginPath()
            ctx.moveTo(hx, chart.padT)
            ctx.lineTo(hx, chart.socTop + chart.socH)
            ctx.stroke()
            ctx.globalAlpha = 1
            var hrow = chart.rowAtMinute(chart.hoverMinute)
            var line1 = chart.timeText(chart.hoverMinute) + (hrow ? ("  " + (hrow.type === "charge" ? qsTr("充电") : qsTr("放电")) + " · " + hrow.priceLabel) : qsTr("  待机"))
            var socValue = (chart.analysis && chart.analysis.soc && chart.analysis.soc[chart.hoverMinute] !== undefined)
                ? chart.analysis.soc[chart.hoverMinute] : null
            var line2 = socValue === null ? "" : ("SOC " + Number(socValue).toFixed(1) + "%" + (hrow && hrow.overnight ? qsTr(" · 跨夜") : ""))
            var tipW = 168
            var tipH = line2 === "" ? 26 : 42
            var tipX = Math.min(Math.max(4, chart.hoverX + 12), w - tipW - 4)
            var tipY = Math.max(4, chart.hoverY - tipH - 10)
            ctx.fillStyle = theme.glassPaneTop
            ctx.strokeStyle = theme.glassBorder
            ctx.lineWidth = 1
            ctx.beginPath()
            ctx.rect(tipX, tipY, tipW, tipH)
            ctx.fill()
            ctx.stroke()
            ctx.fillStyle = theme.textPrimary
            ctx.font = "12px 'Microsoft YaHei UI'"
            ctx.textAlign = "left"
            ctx.textBaseline = "top"
            ctx.fillText(line1, tipX + 8, tipY + 6)
            if (line2 !== "")
                ctx.fillText(line2, tipX + 8, tipY + 23)
        }
    }

    function timeText(minutes) {
        var v = Math.max(0, Math.min(1440, Math.round(minutes)))
        var hh = Math.floor(v / 60)
        var mm = v % 60
        return (hh < 10 ? "0" : "") + hh + ":" + (mm < 10 ? "0" : "") + mm
    }
}
