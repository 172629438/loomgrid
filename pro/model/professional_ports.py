from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

# 兼容性再导出：professional.py / professional_plot.py 通过 `ports.<name>` 访问这些符号。
# 用显式同名别名（PEP 484 re-export）让 ruff 识别为再导出；删掉会破坏调用方。
from core.spaces import (
    calc_capacity_for_days as calc_capacity_for_days,
    compute_segmented_spaces as compute_segmented_spaces,
    integrate_by_segments as integrate_by_segments,
    space_curves_for_day as space_curves_for_day,
)
from core.periods import (
    PeriodType as PeriodType,
    _segment_periods as _segment_periods,
)
from services.timeline import unify_time_resolution
from services.pvfeedback import pv_feedback


@dataclass(frozen=True)
class PVResult:
    dates: list[str]
    energy: np.ndarray
    power: np.ndarray


def defaults() -> tuple[int, int]:
    # v3.2.31fix: Pro 端默认 DOD / 系统效率（%）接高级模式（PRO_DOD_PCT=95 / PRO_SYS_EFF_PCT=93）。
    try:
        from core.advanced_params import get_param
        return (int(get_param("PRO_DOD_PCT")), int(get_param("PRO_SYS_EFF_PCT")))
    except Exception:
        from core.models import BESS_DOD_DEFAULT, BESS_SYS_EFF_DEFAULT
        return (
            int(round(BESS_DOD_DEFAULT * 100)),
            int(round(BESS_SYS_EFF_DEFAULT * 100)),
        )


# 复合键：`2024-01#2:Sheet1`（同月多工作表）也必须能取出月份号。
_MONTH_PREFIX = re.compile(r"^\s*(\d{4})\s*[-/]\s*(\d{1,2})")


def month_number(value: str) -> int | None:
    """同 Fusion v2.3.40 `_parse_month_num`（300-321）："YYYY-MM" → 1..12，无法识别→None。"""
    if not value:
        return None
    s = str(value).strip()
    match = _MONTH_PREFIX.match(s)
    if match:
        m = int(match.group(2))
        return m if 1 <= m <= 12 else None
    if '-' in s:
        parts = s.split('-')
        if len(parts) < 2:
            return None
        s = parts[1]
    try:
        m = int(s)
    except (TypeError, ValueError):
        return None
    return m if 1 <= m <= 12 else None


def time_hours(labels) -> np.ndarray:
    # 仓库适配点：复用原有时间解析函数。
    from core.timegrid import _parse_min, _normalize_time_column_name

    return np.asarray(
        [
            _parse_min(_normalize_time_column_name(t)) / 60.0
            for t in labels
        ],
        dtype=float,
    )


def unify(monthly: dict) -> dict:
    result = unify_time_resolution(monthly)
    return result if isinstance(result, dict) else monthly


def daily_values(
    charge: list[np.ndarray],
    discharge: list[np.ndarray],
    basis: str,
) -> np.ndarray:
    """
    输入是已经完成规划选段、占位零过滤后的同向数组列表。

    仓库适配契约：
      min_feasible -> min(所有参与段)
      full_load    -> max(min(c_i, d_i))
    返回一维 float 数组，长度为参与分析的天数。
    """
    from services.capacity import DemandBasis, daily_demand_series

    if not charge and not discharge:
        return np.empty(0, dtype=float)

    n = len((charge or discharge)[0])

    # 任何口径下，缺充电侧或缺放电侧都没有可执行的日循环。
    if not charge or not discharge:
        return np.zeros(n, dtype=float)

    # 这里假定 DemandBasis 的枚举值与旧版逻辑值一致，
    # 且 daily_demand_series 接受两个方向的数组列表。
    result = daily_demand_series(
        charge,
        discharge,
        basis=DemandBasis(basis),
    )
    values = np.asarray(result, dtype=float)

    if values.ndim != 1 or len(values) != n:
        raise ValueError(
            f"容量服务返回长度异常: expected={n}, shape={values.shape}"
        )

    return values


def feedback(
    load_array,
    time_labels,
    date_labels,
    multiplier: float,
) -> PVResult:
    result = pv_feedback(
        load_array,
        time_labels,
        date_labels,
        multiplier=multiplier,
    )

    # services.pvfeedback.pv_feedback 返回 dict：
    #   {"total_energy_kwh", "max_power_kw", "negative_points", "has_negative",
    #    "daily": [{"date", "energy_kwh", "max_power_kw"}, ...]}
    daily = result.get("daily") if isinstance(result, Mapping) else None
    if not daily:
        raise TypeError(
            "pv_feedback 返回结构不匹配，请核对 professional_ports.feedback"
        )

    dates = [str(d.get("date", "")) for d in daily]
    energy = np.asarray([d.get("energy_kwh", 0.0) for d in daily], dtype=float)
    power = np.asarray([d.get("max_power_kw", 0.0) for d in daily], dtype=float)

    if len(energy) != len(power) or len(dates) != len(energy):
        raise ValueError("光伏返送日期、电量、功率长度不一致")

    return PVResult(dates, energy, power)
