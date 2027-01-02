# -*- coding: utf-8 -*-
"""充放策略生成器图表导出（QPainter 渲染）。

把 24h 状态/SOC 图与多策略对比图渲染成位图或矢量文件：
- 格式由后缀决定：png / jpg / jpeg / svg / pdf；
- 背景：theme（跟随当前主题）/ white / lightgray / transparent；
- DPI：仅位图与 PDF 生效（150 / 200 / 300 / 600）。
纯 QtGui/QtSvg，无 QML 依赖，可被 pytest 直接驱动。
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSize, QSizeF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPageSize,
    QPainter,
    QPainterPath,
    QPdfWriter,
    QPen,
    QPolygonF,
)
from PySide6.QtSvg import QSvgGenerator

from lgui.theme import theme_map

SUPPORTED_FORMATS = (".png", ".jpg", ".jpeg", ".svg", ".pdf")
BACKGROUNDS = ("theme", "white", "lightgray", "transparent")
DPI_CHOICES = (150, 200, 300, 600)


def _color(value: Any, alpha: float | None = None) -> QColor:
    color = QColor(value) if isinstance(value, QColor) else QColor(str(value or "#000000"))
    if not color.isValid():
        color = QColor("#000000")
    if alpha is not None:
        color.setAlphaF(max(0.0, min(1.0, float(alpha))))
    return color


def _price_color(palette: dict[str, Any], key: str) -> QColor:
    if key == "spike":
        return _color(palette.get("danger", "#d9534f"))
    if key == "peak":
        return _color(palette.get("warn", "#e0a030"))
    if key == "valley":
        return _color(palette.get("ok", "#3fa372"))
    if key == "deep_valley":
        return _color(palette.get("info", "#3f7fd0"))
    return _color(palette.get("accent", "#e8c87a"))


def _font(pixel: float, bold: bool = False) -> QFont:
    font = QFont("Microsoft YaHei UI")
    font.setPixelSize(max(7, int(round(pixel))))
    if bold:
        font.setWeight(QFont.Weight.DemiBold)
    return font


def _background_color(background: str, palette: dict[str, Any]) -> QColor:
    if background == "white":
        return QColor("#FFFFFF")
    if background == "lightgray":
        return QColor("#F2F2F2")
    if background == "transparent":
        return QColor(0, 0, 0, 0)
    return _color(palette.get("surfaceInput", "#14181c"))


def _draw_schedule(painter: QPainter, width: int, height: int, analysis: dict[str, Any],
                   style: dict[str, Any], palette: dict[str, Any], title: str) -> None:
    """在逻辑坐标 (0,0,width,height) 里画 24h 状态/SOC 图（含标题与图例）。"""
    header = 38
    pad_l, pad_r, pad_t, pad_b, lane_h = 48.0, 14.0, 8.0, 22.0, 30.0
    cw = max(10.0, width - pad_l - pad_r)
    soc_top = header + pad_t + lane_h + 12.0
    soc_h = max(10.0, height - soc_top - pad_b)

    def x_of(minute: float) -> float:
        return pad_l + minute / 1440.0 * cw

    def y_soc(value: float) -> float:
        v = max(0.0, min(100.0, float(value)))
        return soc_top + (1.0 - v / 100.0) * soc_h

    # 标题
    painter.setFont(_font(14, True))
    painter.setPen(_color(palette.get("textPrimary", "#e8e8e8")))
    painter.drawText(QRectF(14, 6, cw * 0.45, 26), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                     title or "24 小时状态与 SOC")

    # 图例（右上角）
    painter.setFont(_font(11))
    metrics = painter.fontMetrics()
    x = float(width) - 14.0
    legend_y = 19.0
    # 从右往左：SOC / 状态 / 五段电价
    for label, kind in (("充放状态", "state"), ("SOC", "soc")):
        tw = metrics.horizontalAdvance(label)
        x -= tw
        painter.setPen(_color(palette.get("textSecondary", "#9aa3ad")))
        painter.drawText(QPointF(x, legend_y), label)
        x -= 20
        painter.setPen(QPen(_color(palette.get("textSecondary", "#9aa3ad")) if kind == "state"
                            else _color(palette.get("accent", "#e8c87a")), 1.6))
        painter.drawLine(QPointF(x, legend_y - 4), QPointF(x + 14, legend_y - 4))
        x -= 12
    labels = {"spike": "尖峰", "peak": "峰", "flat": "平", "valley": "谷", "deep_valley": "深谷"}
    for pt in ("deep_valley", "valley", "flat", "peak", "spike"):
        tw = metrics.horizontalAdvance(labels[pt])
        x -= tw
        painter.setPen(_color(palette.get("textSecondary", "#9aa3ad")))
        painter.drawText(QPointF(x, legend_y), labels[pt])
        x -= 14
        painter.fillRect(QRectF(x, legend_y - 9, 10, 10), QBrush(_color(_price_color(palette, pt), 0.85)))
        x -= 10
        if x < cw * 0.45:
            break

    soc = analysis.get("soc") or []
    states = analysis.get("states") or []
    bands = analysis.get("priceBands") or []
    warnings = analysis.get("warnings") or []
    battery = analysis.get("battery") or {}

    # 电价底色
    for band in bands:
        painter.fillRect(QRectF(x_of(band["start"]), header, x_of(band["end"]) - x_of(band["start"]),
                                 lane_h + 12 + soc_h), QBrush(_color(_price_color(palette, band["priceType"]), 0.12)))
    # 告警带
    for warning in warnings:
        color = _color(palette.get("danger", "#d9534f")) if warning.get("kind") == "soc_min" else _color(palette.get("warn", "#e0a030"))
        painter.fillRect(QRectF(x_of(warning["start"]), soc_top, max(2.0, x_of(warning["end"]) - x_of(warning["start"])), soc_h),
                         QBrush(_color(color, 0.22)))

    # 网格与刻度
    painter.setFont(_font(11))
    for tick in (0, 25, 50, 75, 100):
        gy = y_soc(tick)
        painter.setPen(QPen(_color(palette.get("borderSubtle", "#2a2f35")), 1.0))
        painter.drawLine(QPointF(pad_l, gy), QPointF(pad_l + cw, gy))
        painter.setPen(_color(palette.get("textTertiary", "#6b747e")))
        painter.drawText(QRectF(0, gy - 8, pad_l - 6, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(tick))

    # SOC 上下限虚线
    for key, color_key in (("soc_max", "warn"), ("soc_min", "danger")):
        raw = battery.get(key)
        if raw is None:
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        pen = QPen(_color(palette.get(color_key, "#e0a030")), 1.0, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawLine(QPointF(pad_l, y_soc(value)), QPointF(pad_l + cw, y_soc(value)))

    # 充放状态泳道
    lane_mid = header + pad_t + lane_h / 2.0
    lane_top = header + pad_t + 3.0
    lane_bottom = header + pad_t + lane_h - 3.0

    def state_y(value: int) -> float:
        return lane_top if value > 0 else (lane_bottom if value < 0 else lane_mid)

    painter.setPen(QPen(_color(palette.get("textSecondary", "#9aa3ad")), 1.5))
    if states:
        poly = QPolygonF()
        poly.append(QPointF(x_of(0), state_y(states[0])))
        previous = states[0]
        for minute in range(1, min(len(states), 1440)):
            current = states[minute]
            if current != previous:
                poly.append(QPointF(x_of(minute), state_y(previous)))
                poly.append(QPointF(x_of(minute), state_y(current)))
                previous = current
        poly.append(QPointF(x_of(1440), state_y(previous)))
        painter.drawPolyline(poly)
    painter.setPen(_color(palette.get("textTertiary", "#6b747e")))
    painter.drawText(QRectF(0, lane_top - 8, pad_l - 6, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "充")
    painter.drawText(QRectF(0, lane_bottom - 8, pad_l - 6, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "放")

    # SOC 曲线
    if len(soc) > 1:
        painter.setPen(QPen(_color(palette.get("accent", "#e8c87a")), 2.0))
        path = QPainterPath()
        step = max(1, len(soc) // 720)
        # v3.2.31fix（F-EXPORT-01）：NaN 原被 y_soc clamp 成 100 画到图顶；非有限点直接跳过。
        _pts = [(0, soc[0])] + [(i, soc[i]) for i in range(step, len(soc), step)] + [(len(soc) - 1, soc[-1])]
        _started = False
        for _i, _v in _pts:
            try:
                _fv = float(_v)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(_fv):
                continue
            if not _started:
                path.moveTo(x_of(_i), y_soc(_fv))
                _started = True
            else:
                path.lineTo(x_of(_i), y_soc(_fv))
        if _started:
            painter.drawPath(path)

    # 边界样式：状态变化虚线 / 填充区
    transitions = [minute for minute in range(1, len(states)) if states[minute] != states[minute - 1]]
    try:
        fill_alpha = float(style.get("fill_alpha", 0.1))
    except (TypeError, ValueError):
        fill_alpha = 0.1
    try:
        line_alpha = float(style.get("alpha", 0.6))
    except (TypeError, ValueError):
        line_alpha = 0.6
    try:
        line_width = max(0.5, float(style.get("linewidth", 0.8)))
    except (TypeError, ValueError):
        line_width = 0.8
    try:
        fill_width = max(1.0, float(style.get("fill_width_min", 3.0)))
    except (TypeError, ValueError):
        fill_width = 3.0
    if style.get("show_fill") is True:
        band_w = max(2.0, cw * fill_width / 1440.0)
        for minute in transitions:
            painter.fillRect(QRectF(x_of(minute) - band_w / 2.0, soc_top, band_w, soc_h),
                             QBrush(_color(palette.get("accent", "#e8c87a"), fill_alpha)))
    if transitions:
        pen = QPen(_color(palette.get("textSecondary", "#9aa3ad"), line_alpha), line_width, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        for minute in transitions:
            painter.drawLine(QPointF(x_of(minute), header + pad_t + lane_h + 4), QPointF(x_of(minute), soc_top + soc_h))

    # 时间轴
    painter.setPen(_color(palette.get("textTertiary", "#6b747e")))
    for hour in (0, 6, 12, 18, 24):
        tx = x_of(hour * 60)
        align = Qt.AlignmentFlag.AlignHCenter
        if hour == 24:
            align = Qt.AlignmentFlag.AlignRight
        elif hour == 0:
            align = Qt.AlignmentFlag.AlignLeft
        painter.drawText(QRectF(tx - 30, height - pad_b + 2, 60, 18), int(align) | int(Qt.AlignmentFlag.AlignVCenter), f"{hour}:00")


def render_schedule(analysis: dict[str, Any], style: dict[str, Any] | None, *,
                    theme: str = "deep", palette: str = "obsidian",
                    title: str = "", width: int = 1240, height: int = 420,
                    background: str = "theme", dpi: int = 150) -> QImage:
    """渲染为 QImage（便于测试/内嵌）；背景 transparent 也保留 alpha。"""
    tokens = theme_map(theme, False, palette)
    image = QImage(int(width * dpi / 96.0), int(height * dpi / 96.0), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(_background_color(background, tokens))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.scale(dpi / 96.0, dpi / 96.0)
    _draw_schedule(painter, width, height, analysis, style or {}, tokens, title)
    painter.end()
    return image


def _draw_compare(painter: QPainter, width: int, height: int, results: list[dict[str, Any]],
                  palette: dict[str, Any], title: str) -> None:
    header = 38.0
    pad_l, pad_r, pad_t, pad_b = 40.0, 14.0, 8.0, 22.0
    cw = max(10.0, width - pad_l - pad_r)
    ch = max(10.0, height - header - pad_t - pad_b)
    series = palette.get("series") or ["#e8c87a", "#4a9e8f", "#c86b4a", "#5b8fd6", "#9b7fd4"]
    if not isinstance(series, list) or not series:
        series = ["#e8c87a", "#4a9e8f", "#c86b4a", "#5b8fd6", "#9b7fd4"]

    def color_of(index: int) -> QColor:
        return _color(series[index % len(series)])

    painter.setFont(_font(14, True))
    painter.setPen(_color(palette.get("textPrimary", "#e8e8e8")))
    painter.drawText(QRectF(14, 6, width * 0.4, 26), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title)

    # 图例：每条策略一段色线 + 名称（截断到约 16 字）
    painter.setFont(_font(11))
    metrics = painter.fontMetrics()
    lx = width * 0.42
    for index, item in enumerate(results):
        name = str(item.get("name", ""))
        if len(name) > 14:
            name = name[:13] + "…"
        tw = metrics.horizontalAdvance(name)
        if lx + 30 + tw > width - 10:
            break
        painter.setPen(QPen(color_of(index), 2.0))
        painter.drawLine(QPointF(lx, 19), QPointF(lx + 16, 19))
        painter.setPen(_color(palette.get("textSecondary", "#9aa3ad")))
        painter.drawText(QPointF(lx + 20, 23), name)
        lx += 34 + tw

    def y_of(value: float) -> float:
        v = max(0.0, min(100.0, float(value)))
        return header + pad_t + (1.0 - v / 100.0) * ch

    painter.setFont(_font(11))
    for tick in (0, 25, 50, 75, 100):
        gy = y_of(tick)
        painter.setPen(QPen(_color(palette.get("borderSubtle", "#2a2f35")), 1.0))
        painter.drawLine(QPointF(pad_l, gy), QPointF(pad_l + cw, gy))
        painter.setPen(_color(palette.get("textTertiary", "#6b747e")))
        painter.drawText(QRectF(0, gy - 8, pad_l - 6, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(tick))

    for index, item in enumerate(results):
        soc = item.get("soc") or []
        if len(soc) < 2:
            continue
        painter.setPen(QPen(color_of(index), 1.8))
        path = QPainterPath()
        path.moveTo(pad_l, y_of(soc[0]))
        step = 15.0
        for sample in range(1, len(soc)):
            minute = min(1440.0, sample * step)
            path.lineTo(pad_l + minute / 1440.0 * cw, y_of(soc[sample]))
        painter.drawPath(path)

    painter.setPen(_color(palette.get("textTertiary", "#6b747e")))
    for hour in (0, 6, 12, 18, 24):
        tx = pad_l + hour / 24.0 * cw
        align = Qt.AlignmentFlag.AlignHCenter
        if hour == 24:
            align = Qt.AlignmentFlag.AlignRight
        elif hour == 0:
            align = Qt.AlignmentFlag.AlignLeft
        painter.drawText(QRectF(tx - 30, height - pad_b + 2, 60, 18), int(align) | int(Qt.AlignmentFlag.AlignVCenter), f"{hour}:00")


def render_compare(results: list[dict[str, Any]], *, theme: str = "deep", palette: str = "obsidian",
                   title: str = "策略对比", width: int = 1240, height: int = 460,
                   background: str = "theme", dpi: int = 150) -> QImage:
    tokens = theme_map(theme, False, palette)
    image = QImage(int(width * dpi / 96.0), int(height * dpi / 96.0), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(_background_color(background, tokens))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.scale(dpi / 96.0, dpi / 96.0)
    _draw_compare(painter, width, height, results, tokens, title)
    painter.end()
    return image


def save_schedule(path: str | Path, analysis: dict[str, Any], style: dict[str, Any] | None, *,
                  theme: str = "deep", palette: str = "obsidian", title: str = "",
                  background: str = "theme", dpi: int = 150,
                  width: int = 1240, height: int = 420) -> str:
    """按后缀导出 24h 状态/SOC 图；返回实际格式（png/jpeg/svg/pdf）。"""
    target = Path(path)
    suffix = target.suffix.lower()
    if suffix not in SUPPORTED_FORMATS:
        raise ValueError(f"不支持的图表格式：{suffix or '（无后缀）'}（支持 png/jpg/jpeg/svg/pdf）")
    if background not in BACKGROUNDS:
        background = "theme"
    dpi = int(dpi) if int(dpi) in DPI_CHOICES else 150
    target.parent.mkdir(parents=True, exist_ok=True)
    tokens = theme_map(theme, False, palette)
    bg = _background_color(background, tokens)
    if suffix == ".svg":
        generator = QSvgGenerator()
        generator.setFileName(str(target))
        generator.setSize(QSize(width, height))
        generator.setViewBox(QRectF(0, 0, width, height))
        generator.setTitle(title or "24 小时状态与 SOC")
        painter = QPainter(generator)
        _active = painter.isActive()
        _draw_schedule(painter, width, height, analysis, style or {}, tokens, title)
        painter.end()
        # v3.2.31fix（F-EXPORT-01）：设备打开失败/文件没写出一律抛 OSError，不再报成功。
        if not _active or not target.is_file() or target.stat().st_size == 0:
            raise OSError(f"写入 SVG 失败：{target}")
        return "svg"
    if suffix == ".pdf":
        writer = QPdfWriter(str(target))
        writer.setTitle(title or "24 小时状态与 SOC")
        writer.setResolution(dpi)
        page_w_mm = width * 25.4 / 96.0
        page_h_mm = height * 25.4 / 96.0
        writer.setPageSize(QPageSize(QSizeF(page_w_mm, page_h_mm), QPageSize.Unit.Millimeter))
        writer.setPageMargins(QMarginsF(0, 0, 0, 0))
        painter = QPainter(writer)
        _active = painter.isActive()
        painter.scale(dpi / 96.0, dpi / 96.0)
        _draw_schedule(painter, width, height, analysis, style or {}, tokens, title)
        painter.end()
        if not _active or not target.is_file() or target.stat().st_size == 0:
            raise OSError(f"写入 PDF 失败：{target}")
        return "pdf"
    image = QImage(int(width * dpi / 96.0), int(height * dpi / 96.0), QImage.Format.Format_ARGB32_Premultiplied)
    if background == "transparent" and suffix in (".jpg", ".jpeg"):
        image.fill(QColor("#FFFFFF"))
    else:
        image.fill(bg)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.scale(dpi / 96.0, dpi / 96.0)
    _draw_schedule(painter, width, height, analysis, style or {}, tokens, title)
    painter.end()
    fmt = "JPEG" if suffix in (".jpg", ".jpeg") else "PNG"
    if not image.save(str(target), fmt, 95 if fmt == "JPEG" else -1):  # type: ignore[call-overload]
        raise OSError(f"写入图表失败：{target}")
    return "jpeg" if fmt == "JPEG" else "png"


def save_compare(path: str | Path, results: list[dict[str, Any]], *, theme: str = "deep",
                 palette: str = "obsidian", title: str = "策略对比", background: str = "theme",
                 dpi: int = 150, width: int = 1240, height: int = 460) -> str:
    """按后缀导出多策略 SOC 对比图；返回实际格式。"""
    target = Path(path)
    suffix = target.suffix.lower()
    if suffix not in SUPPORTED_FORMATS:
        raise ValueError(f"不支持的图表格式：{suffix or '（无后缀）'}")
    if background not in BACKGROUNDS:
        background = "theme"
    dpi = int(dpi) if int(dpi) in DPI_CHOICES else 150
    target.parent.mkdir(parents=True, exist_ok=True)
    tokens = theme_map(theme, False, palette)
    bg = _background_color(background, tokens)
    if suffix == ".svg":
        generator = QSvgGenerator()
        generator.setFileName(str(target))
        generator.setSize(QSize(width, height))
        generator.setViewBox(QRectF(0, 0, width, height))
        generator.setTitle(title)
        painter = QPainter(generator)
        _active = painter.isActive()
        _draw_compare(painter, width, height, results, tokens, title)
        painter.end()
        if not _active or not target.is_file() or target.stat().st_size == 0:
            raise OSError(f"写入 SVG 失败：{target}")
        return "svg"
    if suffix == ".pdf":
        writer = QPdfWriter(str(target))
        writer.setTitle(title)
        writer.setResolution(dpi)
        writer.setPageSize(QPageSize(QSizeF(width * 25.4 / 96.0, height * 25.4 / 96.0), QPageSize.Unit.Millimeter))
        writer.setPageMargins(QMarginsF(0, 0, 0, 0))
        painter = QPainter(writer)
        _active = painter.isActive()
        painter.scale(dpi / 96.0, dpi / 96.0)
        _draw_compare(painter, width, height, results, tokens, title)
        painter.end()
        if not _active or not target.is_file() or target.stat().st_size == 0:
            raise OSError(f"写入 PDF 失败：{target}")
        return "pdf"
    image = QImage(int(width * dpi / 96.0), int(height * dpi / 96.0), QImage.Format.Format_ARGB32_Premultiplied)
    if background == "transparent" and suffix in (".jpg", ".jpeg"):
        image.fill(QColor("#FFFFFF"))
    else:
        image.fill(bg)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.scale(dpi / 96.0, dpi / 96.0)
    _draw_compare(painter, width, height, results, tokens, title)
    painter.end()
    fmt = "JPEG" if suffix in (".jpg", ".jpeg") else "PNG"
    if not image.save(str(target), fmt, 95 if fmt == "JPEG" else -1):  # type: ignore[call-overload]
        raise OSError(f"写入图表失败：{target}")
    return "jpeg" if fmt == "JPEG" else "png"


__all__ = [
    "BACKGROUNDS", "DPI_CHOICES", "SUPPORTED_FORMATS",
    "render_compare", "render_schedule", "save_compare", "save_schedule",
]
