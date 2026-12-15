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


def rainflow_count(series) -> dict:
    """ASTM E1049-85 turning-point 3-point 简化法 rainflow 计数。

    Args:
        series: 一维序列（SOC kWh、载荷 kW、… 单位不限；同一单位即可）

    Returns:
        {'cycles': [幅度...],        # 完整循环的 range（单位同输入）
         'half_cycles': [幅度...],   # 残余半循环
         'n_full': int, 'efc': float} # EFC = n_full + 0.5×n_half
    """
    x = [float(v) for v in series]
    if len(x) < 2:
        return {"cycles": [], "half_cycles": [], "n_full": 0, "efc": 0.0}
    # 1) 取转折点（去单调中点）
    tp = [x[0]]
    for v in x[1:]:
        if v == tp[-1]:
            continue
        if len(tp) == 1 or (tp[-1] - tp[-2]) * (v - tp[-1]) < 0:
            tp.append(v)
        else:
            tp[-1] = v
    # 2) 3 点计数：若 |c−b| ≤ |b−a| → b→c 是一个完整循环
    cycles = []
    stack = []
    for p in tp:
        stack.append(p)
        while len(stack) >= 3:
            a, b, c = stack[-3], stack[-2], stack[-1]
            if abs(c - b) <= abs(b - a):
                cycles.append(abs(c - b))
                del stack[-2:]
            else:
                break
    half = [abs(stack[i + 1] - stack[i]) for i in range(len(stack) - 1)]
    return {"cycles": cycles, "half_cycles": half,
            "n_full": len(cycles), "efc": float(len(cycles) + 0.5 * len(half))}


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
    tp = [x[0]]
    for v in x[1:]:
        if v == tp[-1]:
            continue
        if len(tp) == 1 or (tp[-1] - tp[-2]) * (v - tp[-1]) < 0:
            tp.append(v)
        else:
            tp[-1] = v
    return tp


def rainflow_count_4point(series) -> dict:
    """ASTM E1049-85 四点法 rainflow 计数。

    规则（4 个相邻转折点 A-B-C-D）：若 |C−B| ≤ |B−A| 且 |C−B| ≤ |D−C|
    （即 B-C 落在 A-D 内），则 B-C 是一个完整循环 → 计数并删掉 B、C，从头再来。
    剩下的转折点相邻幅度算半循环。EFC = n_full + 0.5×n_half。

    与 `rainflow_count`（turning-point 3 点法）是同一标准下的两种实现；
    两者对同一序列的 EFC 应一致（测试里互相印证）。
    """
    x = [float(v) for v in series]
    if len(x) < 2:
        return {"cycles": [], "half_cycles": [], "n_full": 0, "efc": 0.0}
    pts = _turning_points(x)
    cycles = []
    changed = True
    while changed and len(pts) >= 4:
        changed = False
        i = 0
        while i <= len(pts) - 4:
            a, b, c, d = pts[i], pts[i + 1], pts[i + 2], pts[i + 3]
            r = abs(c - b)
            if r <= abs(b - a) and r <= abs(d - c):
                cycles.append(r)
                del pts[i + 1:i + 3]
                changed = True
                break
            i += 1
    half = [abs(pts[i + 1] - pts[i]) for i in range(len(pts) - 1)]
    return {"cycles": cycles, "half_cycles": half,
            "n_full": len(cycles), "efc": float(len(cycles) + 0.5 * len(half))}
