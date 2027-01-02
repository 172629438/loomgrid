# -*- coding: utf-8 -*-
"""114 号文容量电价年收益（Ultra v2.19 `calc_capacity_revenue` 原样迁移，2026-12-26）。

仅独立储能（storage_type='grid_side'）适用 —— 用户侧不可申领容量电价（114 号文第三条）。
"""

from __future__ import annotations
from core.advanced_params import get_param

COAL_CAPACITY_PRICE = {
    # 330元/kW·年档
    "云南": 330, "甘肃": 330,
    # 231元/kW·年档
    "四川": 231, "天津": 231,
    # 165元/kW·年档(2026年全国最低标准)
    "浙江": 165, "江苏": 165, "广东": 165, "山东": 165,
    "河北": 165, "河南": 165, "湖北": 165, "湖南": 165,
    "福建": 165, "安徽": 165, "江西": 165, "山西": 165,
    "陕西": 165, "辽宁": 165, "吉林": 165, "黑龙江": 165,
    "广西": 165, "海南": 165, "贵州": 165, "重庆": 165,
    "北京": 165, "上海": 165, "青海": 165, "宁夏": 165,
    "新疆": 165, "西藏": 165, "蒙东": 165, "蒙西": 165,
}

PEAK_DURATION_DEFAULT = 5.0  # 全年最长净负荷高峰持续（h）默认值

CAP_DAYS_PER_YEAR = 330


def calc_capacity_revenue(
    power_kw: float,
    discharge_hours: float,
    province: str | None = None,
    coal_price: float | None = None,
    peak_duration: float | None = None,
    storage_type: str = "user_side",
    project_year: int = 2026,
) -> dict:
    """基于 114 号文计算储能容量电价年收益（含退坡 + 类型校验）。"""
    if storage_type != "grid_side":
        return {
            "annual_revenue": 0, "price_per_kw": 0, "ratio": 0,
            "coal_price": 0, "price_per_kwh": 0, "peak_duration": 0,
            "applicable": False,
            "note": "用户侧储能不适用容量电价(114号文仅覆盖独立储能)",
        }

    if coal_price is None:
        if province:
            # P1-1：UI 省名（“云南省”“四川省”）走 canonical 短名再查煤电基准价。
            from .province_names import canonical_tariff_name

            raw_key = str(province).strip()
            key = canonical_tariff_name(province)
            coal_price = COAL_CAPACITY_PRICE.get(
                raw_key, COAL_CAPACITY_PRICE.get(key, 165)
            )
        else:
            coal_price = 165
    if peak_duration is None or peak_duration <= 0:
        # v3.2.31fix: 高级模式可自定义（原写死 5.0h）。
        peak_duration = float(get_param("CAP_PEAK_DURATION_H"))

    # 114号文退坡规则：2026-2030 按 100/90/80/70/60% 逐年退坡
    _DEGRADATION_SCHEDULE = {2026: 1.00, 2027: 0.90, 2028: 0.80, 2029: 0.70, 2030: 0.60}
    if project_year < 2026:
        deg_factor = 1.00
    elif project_year > 2030:
        deg_factor = 0.60
    else:
        deg_factor = _DEGRADATION_SCHEDULE[project_year]
    coal_price *= deg_factor

    ratio = min(discharge_hours / peak_duration, 1.0) if peak_duration > 0 else 0.0
    price_per_kw = coal_price * ratio
    annual_revenue = price_per_kw * power_kw
    annual_energy = power_kw * discharge_hours * float(get_param("CAP_DAYS_PER_YEAR"))
    price_per_kwh = annual_revenue / max(annual_energy, 1)

    return {
        "annual_revenue": round(annual_revenue, 0),
        "price_per_kw": round(price_per_kw, 1),
        "ratio": round(ratio, 3),
        "coal_price": coal_price,
        "price_per_kwh": round(price_per_kwh, 4),
        "peak_duration": peak_duration,
        "applicable": True,
        "degradation_factor": deg_factor,
        "note": f"114号文容量电价(含{project_year}年退坡系数{deg_factor})",
    }
