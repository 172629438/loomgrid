# -*- coding: utf-8 -*-
"""充放策略生成器共享内核（Pro / Pro Max 共用，纯 Python，无 Qt 依赖）。

包结构：
    constants  常量、默认值、模板、StudioError
    periods    时间文本、时段模型（跨夜/重叠/校验/统计/行视图）、模板、LoomGrid 互转、名称
    battery    电池参数规范化、逐分钟 SOC 仿真、经济估算
    pricing    默认电价、按省分时电价浮比推导电价、由省政策推导策略
    compare    多策略对比（同一电池假设下的 SOC 采样与经济摘要）
    desktop    桌面工具 province_config.json 导入导出

对外统一从 `services.strategy_studio` 导入（本 __init__ 重导出上述全部公开名）。
"""
from __future__ import annotations

import copy

from collections.abc import Mapping
from typing import Any

from .battery import normalize_battery, normalize_prices, simulate
from .compare import compare_strategies
from .constants import (
    BATTERY_PRESETS,
    DEFAULT_BATTERY,
    DEFAULT_BOUNDARY_STYLE,
    DEFAULT_PRICES,
    MAX_NAME_LENGTH,
    MAX_PRICE,
    MAX_SIM_DAYS,
    MINUTES_PER_DAY,
    PRICE_ORDER,
    PRICE_TYPES,
    PRICE_TYPE_DISPLAY,
    STEP_MINUTES,
    STRATEGY_TEMPLATES,
    TYPE_LABELS,
    StudioError,
)
from .desktop import export_desktop_config, groups_to_desktop_entries, parse_desktop_config
from .periods import (
    apply_template,
    clean_periods,
    detect_overlap,
    display_rows,
    expand_overnight,
    from_loomgrid_periods,
    is_clean_name,
    make_period,
    minutes_to_text,
    normalize_price_type,
    parse_time_text,
    parse_type,
    period_duration,
    period_stats,
    sanitize_name,
    template_names,
    to_loomgrid_periods,
    validate_periods,
)
from .optimize import estimate_year, optimize_schedule
from .pricing import derive_from_tou, price_map_from_tou


def _clamp_number(value: Any, default: float, low: float, high: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if number != number or number in (float("inf"), float("-inf")):
        return default
    return max(low, min(high, number))


def copy_boundary_style(style: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """边界虚线/填充样式：以默认值为底合并用户值，返回新字典。

    数值字段做非数字/NaN 回落与范围收敛（线宽 0.5–12、透明度 0–1、填充宽度 1–200），
    避免界面输入空串/乱码把 NaN 带进 QPainter。
    """
    result = copy.deepcopy(DEFAULT_BOUNDARY_STYLE)
    if style:
        for key in DEFAULT_BOUNDARY_STYLE:
            if key in style:
                result[key] = style[key]
    defaults = DEFAULT_BOUNDARY_STYLE
    result["linewidth"] = _clamp_number(result["linewidth"], defaults["linewidth"], 0.5, 12.0)
    result["alpha"] = _clamp_number(result["alpha"], defaults["alpha"], 0.0, 1.0)
    result["fill_alpha"] = _clamp_number(result["fill_alpha"], defaults["fill_alpha"], 0.0, 1.0)
    result["fill_width_min"] = _clamp_number(result["fill_width_min"], defaults["fill_width_min"], 1.0, 200.0)
    show_fill = result.get("show_fill")
    if isinstance(show_fill, str):
        result["show_fill"] = show_fill.strip().lower() in ("1", "true", "yes", "on")
    else:
        result["show_fill"] = bool(show_fill)
    for key in ("color", "fill_color"):
        text = str(result.get(key) or "").strip()
        result[key] = text or defaults[key]
    result["linestyle"] = str(result.get("linestyle") or "").strip() or defaults["linestyle"]
    return result


__all__ = [
    "BATTERY_PRESETS",
    "DEFAULT_BATTERY",
    "DEFAULT_BOUNDARY_STYLE",
    "DEFAULT_PRICES",
    "MAX_NAME_LENGTH",
    "MAX_PRICE",
    "MAX_SIM_DAYS",
    "MINUTES_PER_DAY",
    "PRICE_ORDER",
    "PRICE_TYPES",
    "PRICE_TYPE_DISPLAY",
    "STEP_MINUTES",
    "STRATEGY_TEMPLATES",
    "StudioError",
    "TYPE_LABELS",
    "apply_template",
    "clean_periods",
    "compare_strategies",
    "copy_boundary_style",
    "derive_from_tou",
    "detect_overlap",
    "display_rows",
    "estimate_year",
    "expand_overnight",
    "export_desktop_config",
    "from_loomgrid_periods",
    "groups_to_desktop_entries",
    "is_clean_name",
    "make_period",
    "minutes_to_text",
    "normalize_battery",
    "normalize_price_type",
    "normalize_prices",
    "optimize_schedule",
    "parse_desktop_config",
    "parse_time_text",
    "parse_type",
    "period_duration",
    "period_stats",
    "price_map_from_tou",
    "sanitize_name",
    "simulate",
    "template_names",
    "to_loomgrid_periods",
    "validate_periods",
]
