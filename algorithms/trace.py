# -*- coding: utf-8 -*-
"""可溯源拆解（v3.2.12）：把「一个数」拆回它由哪些项构成，逐项可核。

    npv_breakdown(...)         → 逐年现金流 / 折现因子 / 现值（合计 == calc_npv）
    dispatch_breakdown(...)    → 调度解的充/放电量、购电成本、放电收益、需量成本（合计 == revenue）

用法：
    from loomgrid_algos.trace import npv_breakdown, dispatch_breakdown
    b = npv_breakdown(200000, 1000000, 10, 0.08, 0.0)   # 与 finance.calc_npv 同参
    b['npv'] ≈ finance.calc_npv(...)
"""
from __future__ import annotations

import numpy as np


def npv_breakdown(annual_cashflow: float, investment: float, project_life: int = 15,
                  discount_rate: float = 0.07, degradation: float = 0.02) -> dict:
    """NPV 的逐年拆解。字段口径与 finance.calc_npv 一致（同参同值）。"""
    rows = []
    pv_sum = 0.0
    for y in range(1, project_life + 1):
        cf = annual_cashflow * ((1 - degradation) ** (y - 1))
        df = 1.0 / ((1 + discount_rate) ** y)
        pv = cf * df
        pv_sum += pv
        rows.append({"year": y, "cashflow": round(cf, 4),
                     "discount_factor": round(df, 8), "pv": round(pv, 4)})
    return {"investment": investment, "npv": round(pv_sum - investment, 6),
            "pv_sum": round(pv_sum, 6), "rows": rows}


def dispatch_breakdown(result: dict, load_kw, buy_price, sell_price, dt: float = 0.25,
                       demand_rate: float = 0.0) -> dict:
    """optimal_dispatch_lp 返回字典的拆解。recomputed 应与 result['revenue'] 一致。

    目标函数（最大化的收益）= Σ max(buy,sell)·dis·dt − Σ buy·ch·dt − demand_rate·Σ peak
    """
    ch = np.asarray(result.get("ch", []), dtype=float)
    dis = np.asarray(result.get("dis", []), dtype=float)
    buy = np.asarray(buy_price, dtype=float)
    sell = np.asarray(sell_price, dtype=float)
    benefit = np.maximum(buy, sell)
    ch_kwh = float(ch.sum() * dt)
    dis_kwh = float(dis.sum() * dt)
    buy_cost = float(np.sum(buy * ch) * dt)
    dis_rev = float(np.sum(benefit * dis) * dt)
    peaks = result.get("peak_demands")
    if peaks:
        demand_cost = float(demand_rate * sum(peaks.values()))
    elif "peak_demand" in result and demand_rate:
        demand_cost = float(demand_rate * float(result["peak_demand"]))
    else:
        demand_cost = 0.0
    net = dis_rev - buy_cost - demand_cost
    reported = result.get("revenue")
    return {
        "charge_kwh": round(ch_kwh, 3), "discharge_kwh": round(dis_kwh, 3),
        "buy_cost": round(buy_cost, 2), "discharge_revenue": round(dis_rev, 2),
        "demand_cost": round(demand_cost, 2),
        "recomputed_revenue": round(net, 2), "reported_revenue": reported,
        "match": (reported is None) or abs(net - float(reported)) <= 0.02,
    }
