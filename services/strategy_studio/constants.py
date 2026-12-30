# -*- coding: utf-8 -*-
"""充放策略生成器：常量、默认值、模板与公共异常。"""
from __future__ import annotations

from typing import Any

MINUTES_PER_DAY = 1440
STEP_MINUTES = 30
MAX_NAME_LENGTH = 50
MAX_SIM_DAYS = 31

TYPE_LABELS = {"charge": "充电", "discharge": "放电"}

PRICE_TYPES = ("spike", "peak", "flat", "valley", "deep_valley")
PRICE_TYPE_DISPLAY = {
    "spike": "尖峰",
    "peak": "峰",
    "flat": "平",
    "valley": "谷",
    "deep_valley": "深谷",
}
PRICE_ORDER = ("deep_valley", "valley", "flat", "peak", "spike")

DEFAULT_PRICES = {
    "deep_valley": 0.2,
    "valley": 0.4,
    "flat": 0.7,
    "peak": 1.0,
    "spike": 1.3,
}
MAX_PRICE = 10.0

BATTERY_PRESETS: dict[str, dict[str, float]] = {
    "小型家用(5kWh/2.5kW)": {"capacity": 5.0, "charge_power": 2.5, "discharge_power": 2.5, "efficiency": 0.95},
    "工商业(100kWh/50kW)": {"capacity": 100.0, "charge_power": 50.0, "discharge_power": 50.0, "efficiency": 0.95},
    "大型储能(1000kWh/500kW)": {"capacity": 1000.0, "charge_power": 500.0, "discharge_power": 500.0, "efficiency": 0.95},
}

# 默认 SOC 上下限沿用桌面工具口径 0~100；用户可收紧到 5~95。
DEFAULT_BATTERY: dict[str, float] = {
    "capacity": 100.0,
    "initial_soc": 50.0,
    "charge_power": 10.0,
    "discharge_power": 10.0,
    "efficiency": 0.95,
    "soc_min": 0.0,
    "soc_max": 100.0,
}

DEFAULT_BOUNDARY_STYLE: dict[str, Any] = {
    "color": "#404040",
    "linewidth": 0.8,
    "alpha": 0.6,
    "linestyle": "--",
    "show_fill": False,
    "fill_color": "#808080",
    "fill_alpha": 0.1,
    "fill_width_min": 3.0,
}

STRATEGY_TEMPLATES: dict[str, list[dict[str, Any]]] = {
    "两充两放典型": [
        {"start": 0, "end": 300, "type": "charge", "price_type": "valley"},
        {"start": 480, "end": 660, "type": "discharge", "price_type": "peak"},
        {"start": 720, "end": 780, "type": "charge", "price_type": "flat"},
        {"start": 900, "end": 1080, "type": "discharge", "price_type": "peak"},
    ],
    "一充一放谷电": [
        {"start": 0, "end": 420, "type": "charge", "price_type": "valley"},
        {"start": 540, "end": 780, "type": "discharge", "price_type": "peak"},
    ],
    "深夜充电·上午放电": [
        {"start": 0, "end": 360, "type": "charge", "price_type": "deep_valley"},
        {"start": 480, "end": 660, "type": "discharge", "price_type": "spike"},
    ],
    "全天待机": [],
}


class StudioError(ValueError):
    """可直接展示给界面的业务错误。"""

