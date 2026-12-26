# -*- coding: utf-8 -*-
"""电池老化与循环计数（v3.2.12）。

两件事：
  1. `rainflow_count(series)` —— 对 SOC（或任一序列）做 rainflow 循环计数
     （ASTM E1049-85 的 turning-point / 3-point 简化法）；
  2. `soh_curve_from_cycles(...)` —— 用「等效全循环 EFC + DoD 幂律 + Arrhenius 温度」算年 SOH 曲线。

与 `diagnostics._estimate_degradation` 的关系：那个是「年循环数」直给的线性模型；
这里多了一步：从**真实的 SOC 轨迹**数循环（EFC + DoD 分布），更贴近调度解。

用法：
    from loomgrid_algos import battery
    rc = battery.rainflow_count(soc_kwh)              # efc / cycles / half_cycles
    soh = battery.soh_curve_from_cycles(rc["efc"] * 330, years=10)   # 年 SOH（%）
    dispatch.multi_year_dispatch(..., soh_curve=soh)  # 直接用这条曲线
"""
from __future__ import annotations

import math

R_GAS = 8.314
T_REF = 298.15


def rainflow_count(series, capacity_ref=1.0) -> dict:
    """雨流计数。SOC 为比例时 capacity_ref=1；为 kWh 时传额定容量。

    v3.2.5fix: 原三点法闭合规则错（[0,1,0.8] 得 cycles=[0.2] 丢了残余）；
    现改用四点栈实现，EFC 按原始轨迹的双向吞吐量 /(2×capacity_ref) 算。
    """
    return rainflow_count_4point(series, capacity_ref=capacity_ref)


def soh_curve_from_cycles(efc_per_year: float, years: int = 10,
                          k_cyc: float = 0.000025, dod_avg: float = 0.9,
                          dod_ref: float = 0.9, temp_c: float = 25.0,
                          k_cal: float = 0.012, ea_cal: float = 24000.0,
                          ea_cyc: float = 15000.0) -> list:
    """按 EFC + DoD 幂律 + Arrhenius 算逐年的 SOH（%）。

        Q_loss(y) = k_cal·accel_cal·y + k_cyc·accel_cyc·EFC_total(y)·(dod_avg/dod_ref)^0.8
        accel(T)  = exp( (Ea/R)·(1/298.15 − 1/(T+273.15)) )

    默认系数与 `diagnostics._estimate_degradation` 的 LFP 标定一致（25℃, 365 循环/年 ≈ 89% @5年）。
    """
    t_k = temp_c + 273.15
    accel_cal = math.exp((ea_cal / R_GAS) * (1.0 / T_REF - 1.0 / t_k))
    accel_cyc = math.exp((ea_cyc / R_GAS) * (1.0 / T_REF - 1.0 / t_k))
    dod_factor = (dod_avg / dod_ref) ** 0.8 if dod_ref > 0 else 1.0
    soh = []
    for y in range(1, int(years) + 1):
        q = k_cal * accel_cal * y + k_cyc * accel_cyc * efc_per_year * y * dod_factor
        soh.append(round(max(0.0, 1.0 - q) * 100.0, 2))
    return soh


def _turning_points(x):
    """去单调中点，取转折点（3 点/4 点法共用）。"""
    from itertools import islice

    tp = [x[0]]
    for v in islice(x, 1, None):
        last = tp[-1]
        if v == last:
            continue
        # 相邻非零斜率方向相反即为转折点，避免乘法下溢。
        if len(tp) == 1 or (last > tp[-2]) != (v > last):
            tp.append(v)
        else:
            tp[-1] = v
    return tp


def rainflow_count_4point(series, capacity_ref=1.0) -> dict:
    """四点雨流计数；EFC 按原始 SOC 轨迹的双向吞吐量计算。

    v3.2.5fix: 原实现反复从头扫描删元素（O(n²)）且 EFC 只数循环次数不要幅度；
    现在用栈式四点闭合 + EFC = Σ|ΔSOC| / (2·capacity_ref)。
    """
    capacity_ref = float(capacity_ref)
    if not math.isfinite(capacity_ref) or capacity_ref <= 0:
        raise ValueError("capacity_ref 必须是有限正数")

    x = [float(v) for v in series]
    if not all(math.isfinite(v) for v in x):
        raise ValueError("SOC 序列不能包含 NaN 或 Inf")

    if len(x) < 2:
        return {
            "cycles": [],
            "half_cycles": [],
            "n_full": 0,
            "efc": 0.0,
        }

    # EFC 独立于雨流闭合及残余半循环的分类。
    throughput = math.fsum(
        abs(b - a) for a, b in zip(x, x[1:])
    )
    efc = throughput / (2.0 * capacity_ref)

    cycles = []
    stack = []

    for p in _turning_points(x):
        stack.append(p)

        while len(stack) >= 4:
            a, b, c, d = stack[-4:]
            r = abs(c - b)

            if r > abs(b - a) or r > abs(d - c):
                break

            cycles.append(r)
            del stack[-3:-1]

    half = [
        abs(b - a)
        for a, b in zip(stack, stack[1:])
    ]

    return {
        "cycles": cycles,
        "half_cycles": half,
        "n_full": len(cycles),
        "efc": float(efc),
    }


def compute_cycles(
    charge_kwh,
    discharge_kwh=None,
    capacity_kwh=1.0,
    cycle_metric="efc",
    efc_capacity_basis="rated",
    usable_kwh=None,
):
    """K6 循环口径。

    cycle_metric='efc'  → 等效满充放次数 = 放电量 / 容量基数；
    cycle_metric='cycles' → 完整循环 = min(充电量, 放电量) / 容量基数；
    efc_capacity_basis: 'rated' 用 capacity_kwh；'usable' 用 usable_kwh（未给回退 rated）。
    """
    if cycle_metric not in ("efc", "cycles"):
        raise ValueError("cycle_metric 必须为 efc 或 cycles")
    if efc_capacity_basis not in ("rated", "usable"):
        raise ValueError("efc_capacity_basis 必须为 rated 或 usable")

    capacity = float(capacity_kwh)
    if efc_capacity_basis == "usable" and usable_kwh is not None:
        capacity = float(usable_kwh)
    if not (capacity > 0):
        raise ValueError("容量基数必须 > 0")

    dis = float(discharge_kwh) if discharge_kwh is not None else float(charge_kwh)
    if cycle_metric == "cycles" and discharge_kwh is not None:
        dis = min(float(charge_kwh), float(discharge_kwh))
    return dis / capacity
