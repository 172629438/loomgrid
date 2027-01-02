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

import math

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


def _finite_float(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _result_array(value, size):
    """结果里自带的数组字段：等长、有限的一维数组才采用，否则返回 None。"""
    if value is None:
        return None
    try:
        arr = np.asarray(value, dtype=float)
    except (TypeError, ValueError):
        return None
    if arr.ndim != 1 or arr.shape != (size,) or not np.isfinite(arr).all():
        return None
    return arr


def _empty_breakdown(reported=None, *, status: str, message: str,
                     revenue_basis: str | None = None,
                     feasible: bool = False) -> dict:
    return {
        "feasible": feasible,
        "status": status,
        "verification_status": status,
        "message": message,
        "charge_kwh": 0.0, "discharge_kwh": 0.0,
        "buy_cost": 0.0, "sell_revenue": 0.0, "discharge_revenue": 0.0,
        "charge_cost": 0.0,
        "baseline_energy_cost": 0.0, "baseline_demand_cost": 0.0,
        "baseline_cost": 0.0, "energy_cost": 0.0,
        "demand_cost": 0.0, "operating_cost": 0.0,
        "demand_enabled": False,
        "revenue_basis": revenue_basis or "incremental",
        "recomputed_revenue": 0.0, "reported_revenue": reported,
        "difference": None, "tolerance": 0.02, "match": False,
    }


def _demand_breakdown(result: dict, grid_in: np.ndarray, base_in: np.ndarray,
                      month_index, rate_num: float, demand_limit
                      ) -> tuple[bool, float, float, str | None]:
    """需量费拆解：返回 (demand_enabled, demand_cost, baseline_demand_cost, 错误信息)。"""
    if "demand_enabled" in result:
        demand_enabled = bool(result.get("demand_enabled"))
    elif "demand_cost" in result:
        demand_enabled = True
    elif "peak_demands" in result:
        demand_enabled = True
    elif demand_limit is not None or month_index is not None:
        demand_enabled = True
    else:
        demand_enabled = False
    if not demand_enabled:
        return demand_enabled, 0.0, 0.0, None
    result_demand_cost = _finite_float(result.get("demand_cost"))
    result_base_demand = _finite_float(result.get("baseline_demand_cost"))
    if result_demand_cost is not None:
        demand_cost = result_demand_cost
        baseline_demand_cost = result_base_demand if result_base_demand is not None else 0.0
    elif month_index is not None:
        mi = list(month_index)
        if len(mi) != grid_in.size:
            return demand_enabled, 0.0, 0.0, "month_index 必须与调度数组等长"
        months = list(dict.fromkeys(mi))
        positions = {m: j for j, m in enumerate(months)}
        groups: np.ndarray = np.asarray([positions[m] for m in mi], dtype=int)
        peaks = np.zeros(len(months))
        base_peaks = np.zeros(len(months))
        np.maximum.at(peaks, groups, grid_in)
        np.maximum.at(base_peaks, groups, base_in)
        demand_cost = float(peaks.sum() * rate_num)
        baseline_demand_cost = float(base_peaks.sum() * rate_num)
    else:
        peak_demands = result.get("peak_demands")
        if isinstance(peak_demands, dict) and peak_demands:
            demand_cost = float(rate_num * sum(float(v) for v in peak_demands.values()))
            baseline_demand_cost = result_base_demand or 0.0
        else:
            demand_cost = float(grid_in.max() * rate_num)
            baseline_demand_cost = float(base_in.max() * rate_num)
    return demand_enabled, demand_cost, baseline_demand_cost, None


def dispatch_breakdown(result: dict, load_kw, buy_price, sell_price, dt: float = 0.25,
                       demand_rate: float = 0.0, month_index=None,
                       demand_limit=None, revenue_basis: str | None = None) -> dict:
    """独立复算 optimal_dispatch_lp 的账单，并与 result['revenue'] 对账。

    购售电按净负荷方向分开：购电成本 = Σ grid_in·buy·dt，售电收入 =
    Σ grid_out·sell·dt。incremental 收益 = baseline_cost - operating_cost；
    net 收益 = -operating_cost。需量费只在求解器实际创建 peak 变量时计入。
    """
    if not isinstance(result, dict):
        return _empty_breakdown(status="invalid_result",
                                message="调度结果必须是字典")

    reported = result.get("revenue")
    reported_num = _finite_float(reported)
    basis = revenue_basis if revenue_basis is not None else result.get("revenue_basis", "incremental")
    if result.get("feasible") is False:
        return _empty_breakdown(
            reported, status="infeasible",
            message=str(result.get("message", "调度不可行")),
            revenue_basis=basis, feasible=False,
        )

    try:
        ch = np.asarray(result.get("ch", []), dtype=float)
        dis = np.asarray(result.get("dis", []), dtype=float)
        load = np.asarray(load_kw, dtype=float)
        buy = np.asarray(buy_price, dtype=float)
        sell = np.asarray(sell_price, dtype=float)
    except (TypeError, ValueError) as exc:
        return _empty_breakdown(reported, status="invalid_input",
                                message=f"数组无法转为数值: {exc}",
                                revenue_basis=basis)

    T = ch.size
    if T == 0:
        return _empty_breakdown(reported, status="empty",
                                message="调度数组为空",
                                revenue_basis=basis)
    for name, arr in (("ch", ch), ("dis", dis), ("load_kw", load),
                      ("buy_price", buy), ("sell_price", sell)):
        if arr.ndim != 1 or arr.shape != (T,):
            return _empty_breakdown(reported, status="invalid_shape",
                                    message=f"{name} 必须是与 ch 等长的一维数组",
                                    revenue_basis=basis)
        if not np.isfinite(arr).all():
            return _empty_breakdown(reported, status="non_finite",
                                    message=f"{name} 含 NaN 或 Inf",
                                    revenue_basis=basis)
    dt_num = _finite_float(dt)
    rate_num = _finite_float(demand_rate)
    if dt_num is None or dt_num <= 0 or rate_num is None:
        return _empty_breakdown(reported, status="invalid_input",
                                message="dt 必须为正数，demand_rate 必须有限",
                                revenue_basis=basis)
    if basis not in ("incremental", "net"):
        return _empty_breakdown(reported, status="invalid_input",
                                message="revenue_basis 必须为 'incremental' 或 'net'",
                                revenue_basis=basis)

    base_in = np.maximum(load, 0.0)
    base_out = np.maximum(-load, 0.0)
    # CORE-P2-4: allow_export=False 时调度解里有弃光/限发 absorbs（curtail 变量），
    # 实际购售电是 grid_in/grid_out 字段，不等于 max(load+ch-dis, 0)。优先用结果
    # 字段复算；没有字段时才从负荷与充放重推（旧行为）。
    result_gi = _result_array(result.get("grid_in"), T)
    result_go = _result_array(result.get("grid_out"), T)
    allow_export = result.get("allow_export")
    if result_gi is not None and result_go is not None:
        grid_in = np.maximum(result_gi, 0.0)
        grid_out = np.maximum(result_go, 0.0)
    else:
        net_grid = load + ch - dis
        grid_in = np.maximum(net_grid, 0.0)
        grid_out = np.maximum(-net_grid, 0.0)
    if allow_export is False:
        # 禁止反送：无储能基准也不能计售电抵扣（与 dispatch 口径一致）。
        base_out = np.zeros_like(base_out)
    elif allow_export is None and result_gi is not None and np.any(load < 0):
        # 兼容旧结果（无 allow_export 字段）：baseline_energy_cost 与「只购不售」
        # 基准一致时按禁反送口径复算基准。
        _be = _finite_float(result.get("baseline_energy_cost"))
        if _be is not None:
            _pure_import = float(np.sum(base_in * buy) * dt_num)
            if abs(_be - _pure_import) <= 0.02:
                base_out = np.zeros_like(base_out)

    buy_cost = float(np.sum(grid_in * buy) * dt_num)
    sell_revenue = float(np.sum(grid_out * sell) * dt_num)
    energy_cost = buy_cost - sell_revenue
    baseline_energy_cost = float(np.sum(base_in * buy - base_out * sell) * dt_num)

    pre_net = load + ch
    pre_in = np.maximum(pre_net, 0.0)
    pre_out = np.maximum(-pre_net, 0.0)
    if allow_export is False:
        pre_out = np.zeros_like(pre_out)
    cost_without_discharge = float(np.sum(pre_in * buy - pre_out * sell) * dt_num)
    charge_cost = cost_without_discharge - baseline_energy_cost
    discharge_revenue = cost_without_discharge - energy_cost

    demand_enabled, demand_cost, baseline_demand_cost, _demand_error = (
        _demand_breakdown(result, grid_in, base_in, month_index, rate_num, demand_limit)
    )
    if _demand_error is not None:
        return _empty_breakdown(reported, status="invalid_shape",
                                message=_demand_error,
                                revenue_basis=basis)

    baseline_cost = baseline_energy_cost + baseline_demand_cost
    operating_cost = energy_cost + demand_cost
    recomputed = baseline_cost - operating_cost if basis == "incremental" else -operating_cost
    difference = recomputed - reported_num if reported_num is not None else None
    tolerance = 0.02
    if reported_num is None:
        verification_status = "missing_reported"
    elif difference is not None and abs(difference) <= tolerance:
        verification_status = "ok"
    else:
        verification_status = "mismatch"
    match = verification_status == "ok"

    return {
        "feasible": True,
        "status": "ok",
        "verification_status": verification_status,
        "charge_kwh": round(float(ch.sum() * dt_num), 3),
        "discharge_kwh": round(float(dis.sum() * dt_num), 3),
        "buy_cost": round(buy_cost, 2),
        "sell_revenue": round(sell_revenue, 2),
        "discharge_revenue": round(discharge_revenue, 2),
        "charge_cost": round(charge_cost, 2),
        "baseline_energy_cost": round(baseline_energy_cost, 2),
        "baseline_demand_cost": round(baseline_demand_cost, 2),
        "baseline_cost": round(baseline_cost, 2),
        "energy_cost": round(energy_cost, 2),
        "demand_cost": round(demand_cost, 2),
        "operating_cost": round(operating_cost, 2),
        "demand_enabled": demand_enabled,
        "revenue_basis": basis,
        "recomputed_revenue": round(recomputed, 2),
        "reported_revenue": reported,
        "difference": round(difference, 4) if difference is not None else None,
        "tolerance": tolerance,
        "match": match,
    }
