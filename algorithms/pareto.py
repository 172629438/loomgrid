# -*- coding: utf-8 -*-
"""负载率效率曲线 + 容量 Pareto 扫描（v3.2.12）。

1) `efficiency_curve(load_frac, eta_peak=0.97, eta_low=0.85)`：
   PCS+电池 综合效率随负载率的**经验曲线**（轻载效率低、接近额定最高）。
   这是 shape 假定，不是某厂家曲线——拿到厂家数据后按同签名替换/拟合。

2) `capacity_sweep(...)` + `pareto_front(...)`：
   对一组候选容量逐个跑 optimal_dispatch_lp，得到 年收益 / 投资 / 回收期 / NPV 的多列；
   pareto_front 给「年收益最大 & 回收期最短」两目标下的非支配集。
"""
from __future__ import annotations

try:
    from . import dispatch as _dispatch
except ImportError:                     # 顶层 import（examples 的 sys.path 用法）
    import dispatch as _dispatch  # type: ignore[no-redef]


def efficiency_curve(load_frac: float, eta_peak: float = 0.97, eta_low: float = 0.85) -> float:
    """效率随负载率的经验曲线（0~1 → 单向效率，包在 [eta_low, eta_peak]）。

    shape: η(f) = eta_peak − (eta_peak−eta_low)·(1−min(max(f,0),1))^2
    """
    f = min(max(float(load_frac), 0.0), 1.0)
    return eta_peak - (eta_peak - eta_low) * (1.0 - f) ** 2


def capacity_sweep(load_kw, buy_price, sell_price, capacities, *,
                   Pmax_ratio: float = 0.5, Pmax=None, days_per_year: float = 330.0,
                   investment_per_kwh: float = 750.0, discount_rate: float = 0.06,
                   life: int = 15, degradation: float = 0.015, **lp_kwargs) -> list:
    """容量扫描：每个候选容量跑一次 optimal_dispatch_lp，算 年收益 / 投资 / 回收期 / NPV。

    Returns: [{capacity, power, daily_revenue, annual_revenue, investment, payback_years, npv}]
    """
    rows = []
    for cap in capacities:
        pm = Pmax if Pmax is not None else max(1.0, float(cap) * Pmax_ratio)
        r = _dispatch.optimal_dispatch_lp(load_kw, buy_price, sell_price, batt_kwh=float(cap),
                                          Pmax=float(pm), **lp_kwargs)
        daily = float(r.get("revenue", 0.0)) if r.get("feasible") else 0.0
        annual = daily * days_per_year
        inv = float(cap) * investment_per_kwh
        payback = (inv / annual) if annual > 0 else float("inf")
        npv = -inv + sum(annual * (1 - degradation) ** (y - 1) / (1 + discount_rate) ** y
                         for y in range(1, life + 1))
        rows.append({"capacity": float(cap), "power": float(pm), "daily_revenue": round(daily, 2),
                     "annual_revenue": round(annual, 2), "investment": round(inv, 2),
                     "payback_years": round(payback, 2) if annual > 0 else float("inf"),
                     "npv": round(npv, 2)})
    return rows


def pareto_front(rows, maximize=("annual_revenue",), minimize=("payback_years",)) -> list:
    """非支配集：在 maximize / minimize 两组字段下互不支配的下标列表。"""
    keep = []
    for i, a in enumerate(rows):
        dominated = False
        for j, b in enumerate(rows):
            if i == j:
                continue
            ge = all(b[k] >= a[k] for k in maximize) and all(b[k] <= a[k] for k in minimize)
            gt = any(b[k] > a[k] for k in maximize) or any(b[k] < a[k] for k in minimize)
            if ge and gt:
                dominated = True
                break
        if not dominated:
            keep.append(i)
    return keep
